using System.IO.Compression;
using System.Net;
using System.Security.Cryptography;

namespace Synbai.Launcher;

/// <summary>Downloads, verifies, validates, and installs the full application archive.</summary>
internal static class ApplicationArchiveInstaller
{
    internal sealed record InstallProgress(string Phase, long Bytes, long? TotalBytes, double BytesPerSecond);
    private const long MaxArchiveBytes = 20L * 1024 * 1024 * 1024;
    private const long MaxExpandedBytes = 20L * 1024 * 1024 * 1024;
    private const int MaxEntries = 100_000;

    public static async Task InstallAsync(BootstrapConfig config, string destination, IProgress<InstallProgress>? progress = null, CancellationToken cancellationToken = default)
    {
        ValidateConfig(config);
        string work = Path.Combine(Path.GetTempPath(), "SynbaiMusic-" + Guid.NewGuid().ToString("N"));
        string partial = work + ".zip.part";
        string archive = work + ".zip";
        string stage = work + "-stage";
        try
        {
            progress?.Report(new("download", 0, null, 0));
            await DownloadAsync(new Uri(config.ApplicationArchiveUrl), partial, progress, cancellationToken);
            progress?.Report(new("verify", 0, null, 0));
            await VerifyHashAsync(partial, config.ApplicationArchiveSha256);
            File.Move(partial, archive);
            progress?.Report(new("extract", 0, null, 0));
            ExtractSafely(archive, stage);
            EnsureLayout(stage);
            Directory.CreateDirectory(destination);
            CopyTree(stage, destination);
            EnsureLayout(destination);
        }
        finally
        {
            DeleteFile(partial); DeleteFile(archive); DeleteTree(stage);
        }
    }

    private static void ValidateConfig(BootstrapConfig config)
    {
        if (!Uri.TryCreate(config.ApplicationArchiveUrl, UriKind.Absolute, out Uri? uri)
            || uri.Scheme != Uri.UriSchemeHttps || !string.IsNullOrEmpty(uri.UserInfo)
            || !string.IsNullOrEmpty(uri.Query) || !string.IsNullOrEmpty(uri.Fragment)
            || config.ApplicationArchiveSha256.Length != 64
            || !config.ApplicationArchiveSha256.All(Uri.IsHexDigit))
            throw new InvalidDataException("Arhiva aplicației necesită URL HTTPS public și SHA-256 valid.");
    }

    private static async Task DownloadAsync(Uri uri, string target, IProgress<InstallProgress>? progress, CancellationToken cancellationToken)
    {
        using HttpClient client = new(new HttpClientHandler { AllowAutoRedirect = false })
        { Timeout = TimeSpan.FromHours(4) };
        using HttpResponseMessage response = await GetResponseAsync(client, uri);
        long? length = response.Content.Headers.ContentLength;
        if (length is > MaxArchiveBytes) throw new InvalidDataException("Arhiva depășește limita de download.");
        await using Stream input = await response.Content.ReadAsStreamAsync();
        await using FileStream output = File.Create(target);
        byte[] buffer = new byte[1024 * 1024]; long total = 0; int read;
        DateTime started = DateTime.UtcNow;
        while ((read = await input.ReadAsync(buffer, cancellationToken)) > 0)
        {
            total += read;
            if (total > MaxArchiveBytes) throw new InvalidDataException("Arhiva depășește limita de download.");
            await output.WriteAsync(buffer.AsMemory(0, read));
            double seconds = Math.Max(.001, (DateTime.UtcNow - started).TotalSeconds);
            progress?.Report(new("download", total, length, total / seconds));
        }
        if (length is long expected && total != expected) throw new EndOfStreamException("Download incomplet.");
    }

    private static async Task<HttpResponseMessage> GetResponseAsync(HttpClient client, Uri uri)
    {
        for (int attempt = 0; attempt < 6; attempt++)
        {
            using HttpRequestMessage request = new(HttpMethod.Get, uri);
            HttpResponseMessage response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead);
            if (response.StatusCode is HttpStatusCode.MovedPermanently or HttpStatusCode.Redirect
                or HttpStatusCode.SeeOther or HttpStatusCode.TemporaryRedirect or HttpStatusCode.PermanentRedirect)
            {
                Uri? next = response.Headers.Location; response.Dispose();
                if (next is null || next.Scheme != Uri.UriSchemeHttps || !string.IsNullOrEmpty(next.Query))
                    throw new HttpRequestException("Redirect invalid pentru arhivă.");
                uri = next; continue;
            }
            response.EnsureSuccessStatusCode(); return response;
        }
        throw new HttpRequestException("Prea multe redirect-uri pentru arhivă.");
    }

    private static async Task VerifyHashAsync(string path, string expected)
    {
        await using FileStream stream = File.OpenRead(path);
        string actual = Convert.ToHexString(await SHA256.HashDataAsync(stream));
        if (!actual.Equals(expected, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Verificarea SHA-256 a eșuat.");
    }

    private static void ExtractSafely(string archivePath, string destination)
    {
        Directory.CreateDirectory(destination);
        using ZipArchive archive = ZipFile.OpenRead(archivePath);
        if (archive.Entries.Count is 0 or > MaxEntries) throw new InvalidDataException("Număr invalid de fișiere.");
        string root = Path.GetFullPath(destination) + Path.DirectorySeparatorChar; long expanded = 0;
        foreach (ZipArchiveEntry entry in archive.Entries)
        {
            string relative = SafePath(entry.FullName);
            expanded = checked(expanded + entry.Length);
            if (expanded > MaxExpandedBytes) throw new InvalidDataException("Arhiva se extinde peste limita permisă.");
            if (relative.Length == 0) continue;
            string target = Path.GetFullPath(Path.Combine(destination, relative));
            if (!target.StartsWith(root, StringComparison.OrdinalIgnoreCase)) throw new InvalidDataException("Cale nesigură.");
            if (entry.Name.Length == 0) Directory.CreateDirectory(target);
            else { Directory.CreateDirectory(Path.GetDirectoryName(target)!); using Stream s = entry.Open(); using FileStream d = File.Create(target); s.CopyTo(d); }
        }
    }

    private static string SafePath(string raw)
    {
        string normalized = raw.Replace('\\', '/');
        string[] parts = normalized.Split('/', StringSplitOptions.RemoveEmptyEntries);
        if (normalized.StartsWith('/') || parts.Any(p => p is "." or ".." || p.Contains(':') || p.EndsWith('.') || p.EndsWith(' ')))
            throw new InvalidDataException("Arhiva conține o cale invalidă.");
        return string.Join(Path.DirectorySeparatorChar, parts);
    }

    private static void EnsureLayout(string root)
    {
        string[] required = [Path.Combine(root, "SynbaiMusicStudio.exe"), Path.Combine(root, "synbai", "app.py")];
        if (required.Any(path => !File.Exists(path))) throw new InvalidDataException("Arhiva nu conține layout-ul aplicației.");
    }

    private static void CopyTree(string source, string destination)
    {
        foreach (string file in Directory.EnumerateFiles(source, "*", SearchOption.AllDirectories))
        {
            string relative = Path.GetRelativePath(source, file);
            if (relative.Equals("bootstrap.json", StringComparison.OrdinalIgnoreCase)
                || relative.Equals("SynbaiMusicStudio.exe", StringComparison.OrdinalIgnoreCase)) continue;
            string target = Path.Combine(destination, relative);
            Directory.CreateDirectory(Path.GetDirectoryName(target)!); File.Copy(file, target, true);
        }
    }

    private static void DeleteFile(string path) { try { if (File.Exists(path)) File.Delete(path); } catch (IOException) { } }
    private static void DeleteTree(string path) { try { if (Directory.Exists(path)) Directory.Delete(path, true); } catch (IOException) { } }
}
