using System.IO.Compression;
using System.Net;
using System.Security.Cryptography;
using System.Text;

namespace Synbai.Launcher;

internal sealed record ArchiveDownloadProgress(string Status, long BytesReceived, long? TotalBytes);

internal static class ApplicationArchiveInstaller
{
    private const long MaximumArchiveBytes = 20L * 1024 * 1024 * 1024;
    private const long MaximumExpandedBytes = 20L * 1024 * 1024 * 1024;
    private const int MaximumArchiveEntries = 100_000;
    private const long MinimumFreeSpaceBytes = 512L * 1024 * 1024;
    private static readonly HttpClient Client = new(new HttpClientHandler
    {
        AllowAutoRedirect = false,
        AutomaticDecompression = DecompressionMethods.None
    })
    {
        Timeout = Timeout.InfiniteTimeSpan
    };

    public static async Task DownloadAndInstallAsync(
        BootstrapConfig config,
        string applicationRoot,
        IProgress<ArchiveDownloadProgress>? progress = null,
        CancellationToken cancellationToken = default)
    {
        string expectedHash = config.ApplicationArchiveSha256;
        if (expectedHash.Length != 64 || !expectedHash.All(Uri.IsHexDigit))
            throw new InvalidDataException("The configured application archive SHA-256 is invalid.");
        List<BootstrapArchivePart> parts = config.ApplicationArchiveParts ?? [];
        Uri? archiveUri = parts.Count == 0 ? ValidateArchiveUri(config.ApplicationArchiveUrl) : null;
        if (parts.Count > 16 || (parts.Count > 0 && !string.IsNullOrWhiteSpace(config.ApplicationArchiveUrl)))
            throw new InvalidDataException("The configured application archive parts are invalid.");
        foreach (BootstrapArchivePart part in parts)
        {
            _ = ValidateArchiveUri(part.Url);
            if (part.Size is <= 0 or >= 2L * 1024 * 1024 * 1024
                || part.Sha256.Length != 64 || !part.Sha256.All(Uri.IsHexDigit))
                throw new InvalidDataException("A configured application archive part is invalid.");
        }

        string dataRoot = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "SynbaiMusic");
        string downloadsDirectory = Path.Combine(dataRoot, "downloads");
        string stagingDirectory = Path.Combine(dataRoot, "install-stage-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(downloadsDirectory);
        string sourceIdentity = parts.Count > 0
            ? string.Join("\n", parts.Select(part => $"{part.Url}\n{part.Sha256}\n{part.Size}"))
            : archiveUri!.AbsoluteUri;
        string resumeKey = Convert.ToHexString(SHA256.HashData(
            Encoding.UTF8.GetBytes(sourceIdentity + "\n" + expectedHash))).ToLowerInvariant();
        string partialArchive = Path.Combine(downloadsDirectory, resumeKey + ".zip.part");
        string lengthManifest = partialArchive + ".length";
        string archivePath = partialArchive[..^5];
        bool installed = false;
        List<(string PartPath, string LengthManifest)> downloadedParts = [];

        try
        {
            if (parts.Count == 0)
            {
                await DownloadArchiveAsync(archiveUri!, partialArchive, lengthManifest, progress, cancellationToken);
                progress?.Report(new("Verifying application archive…", 0, null));
                try
                {
                    await VerifyArchiveHashAsync(partialArchive, expectedHash);
                }
                catch
                {
                    TryDeleteFile(partialArchive);
                    TryDeleteFile(lengthManifest);
                    throw;
                }
                File.Move(partialArchive, archivePath);
            }
            else
            {
                long totalPartBytes = parts.Sum(part => part.Size);
                if (totalPartBytes > MaximumArchiveBytes)
                    throw new InvalidDataException("The configured application archive exceeds the download size limit.");
                DriveInfo drive = new(Path.GetPathRoot(downloadsDirectory)
                    ?? throw new IOException("Could not identify the download drive."));
                if (drive.AvailableFreeSpace < checked(totalPartBytes * 2 + MinimumFreeSpaceBytes))
                    throw new IOException("There is not enough free disk space for the split application archive.");

                List<string> partPaths = [];
                foreach (BootstrapArchivePart part in parts)
                {
                    Uri partUri = ValidateArchiveUri(part.Url);
                    string partKey = Convert.ToHexString(SHA256.HashData(
                        Encoding.UTF8.GetBytes(part.Url + "\n" + part.Sha256))).ToLowerInvariant();
                    string partPath = Path.Combine(downloadsDirectory, partKey + ".asset.part");
                    string partManifest = partPath + ".length";
                    downloadedParts.Add((partPath, partManifest));
                    await DownloadArchiveAsync(partUri, partPath, partManifest, progress, cancellationToken);
                    if (new FileInfo(partPath).Length != part.Size)
                    {
                        TryDeleteFile(partPath);
                        TryDeleteFile(partManifest);
                        throw new InvalidDataException("A downloaded application archive part has an invalid size.");
                    }
                    try
                    {
                        await VerifyArchiveHashAsync(partPath, part.Sha256);
                    }
                    catch
                    {
                        TryDeleteFile(partPath);
                        TryDeleteFile(partManifest);
                        throw;
                    }
                    partPaths.Add(partPath);
                }

                progress?.Report(new("Assembling verified application archive…", 0, totalPartBytes));
                await CombineArchivePartsAsync(partPaths, partialArchive, totalPartBytes, progress, cancellationToken);
                try
                {
                    progress?.Report(new("Verifying assembled application archive…", totalPartBytes, totalPartBytes));
                    await VerifyArchiveHashAsync(partialArchive, expectedHash);
                }
                catch
                {
                    TryDeleteFile(partialArchive);
                    throw;
                }
                foreach ((string partPath, string partManifest) in downloadedParts)
                {
                    TryDeleteFile(partPath);
                    TryDeleteFile(partManifest);
                }
                downloadedParts.Clear();
                File.Move(partialArchive, archivePath);
            }
            progress?.Report(new("Extracting application and dependencies…", 0, null));
            ExtractVerifiedArchive(archivePath, stagingDirectory);
            EnsureInstallLayout(stagingDirectory);
            EnsureInstallSpace(applicationRoot);
            progress?.Report(new("Installing application files…", 0, null));
            InstallStagedFiles(stagingDirectory, applicationRoot);
            EnsureInstallLayout(applicationRoot);
            installed = true;
        }
        finally
        {
            TryDeleteFile(archivePath);
            if (installed)
            {
                TryDeleteFile(partialArchive);
                TryDeleteFile(lengthManifest);
                foreach ((string partPath, string partManifest) in downloadedParts)
                {
                    TryDeleteFile(partPath);
                    TryDeleteFile(partManifest);
                }
            }
            TryDeleteDirectory(stagingDirectory);
        }
    }

    private static async Task CombineArchivePartsAsync(
        IReadOnlyList<string> partPaths,
        string targetPath,
        long totalBytes,
        IProgress<ArchiveDownloadProgress>? progress,
        CancellationToken cancellationToken)
    {
        await using FileStream output = new(
            targetPath, FileMode.Create, FileAccess.Write, FileShare.None,
            1024 * 1024, FileOptions.Asynchronous | FileOptions.SequentialScan);
        byte[] buffer = new byte[1024 * 1024];
        long written = 0;
        foreach (string partPath in partPaths)
        {
            await using FileStream input = new(
                partPath, FileMode.Open, FileAccess.Read, FileShare.Read,
                1024 * 1024, FileOptions.Asynchronous | FileOptions.SequentialScan);
            while (true)
            {
                int read = await input.ReadAsync(buffer, cancellationToken);
                if (read == 0) break;
                await output.WriteAsync(buffer.AsMemory(0, read), cancellationToken);
                written += read;
                progress?.Report(new("Assembling verified application archive…", written, totalBytes));
            }
        }
        await output.FlushAsync(cancellationToken);
        if (written != totalBytes)
            throw new EndOfStreamException("The split application archive could not be assembled completely.");
    }

    private static Uri ValidateArchiveUri(string value)
    {
        if (!Uri.TryCreate(value, UriKind.Absolute, out Uri? uri)
            || uri.Scheme != Uri.UriSchemeHttps
            || !string.IsNullOrEmpty(uri.UserInfo)
            || !string.IsNullOrEmpty(uri.Query)
            || !string.IsNullOrEmpty(uri.Fragment))
        {
            throw new InvalidDataException(
                "The application archive must use a public HTTPS URL without query credentials.");
        }

        return uri;
    }

    private static async Task DownloadArchiveAsync(
        Uri uri,
        string target,
        string lengthManifest,
        IProgress<ArchiveDownloadProgress>? progress,
        CancellationToken cancellationToken)
    {
        const int maximumAttempts = 8;
        for (int attempt = 0; attempt < maximumAttempts; attempt++)
        {
            cancellationToken.ThrowIfCancellationRequested();
            long offset = File.Exists(target) ? new FileInfo(target).Length : 0;
            long? savedLength = ReadLengthManifest(lengthManifest);
            if (offset > MaximumArchiveBytes || (savedLength is long known && offset > known))
            {
                TryDeleteFile(target);
                TryDeleteFile(lengthManifest);
                offset = 0;
                savedLength = null;
            }
            if (savedLength is long completeLength && offset == completeLength && offset > 0)
                return;

            try
            {
                using CancellationTokenSource timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
                timeout.CancelAfter(TimeSpan.FromHours(4));
                using HttpResponseMessage response = await GetArchiveResponseAsync(
                    uri, offset > 0 ? offset : null, timeout.Token);
                bool append = response.StatusCode == HttpStatusCode.PartialContent;
                long responseStart = append ? offset : 0;
                if (append && (response.Content.Headers.ContentRange?.Unit != "bytes"
                    || response.Content.Headers.ContentRange.From != offset))
                    throw new InvalidDataException("The archive server returned an invalid resume range.");

                long? responseLength = response.Content.Headers.ContentLength;
                long? totalLength = response.Content.Headers.ContentRange?.Length
                    ?? (responseLength is long length ? responseStart + length : null);
                if (responseLength is < 0 or > MaximumArchiveBytes
                    || totalLength is < 0 or > MaximumArchiveBytes)
                    throw new InvalidDataException("The application archive exceeds the download size limit.");
                if (totalLength is long knownLength)
                    File.WriteAllText(lengthManifest, knownLength.ToString(System.Globalization.CultureInfo.InvariantCulture));

                progress?.Report(new(
                    responseStart > 0 ? "Resuming application and dependency download…" : "Downloading application and dependencies…",
                    responseStart,
                    totalLength));
                await using Stream input = await response.Content.ReadAsStreamAsync(timeout.Token);
                await using FileStream output = new(
                    target,
                    append ? FileMode.Append : FileMode.Create,
                    FileAccess.Write,
                    FileShare.None,
                    1024 * 1024,
                    FileOptions.Asynchronous | FileOptions.SequentialScan);
                byte[] buffer = new byte[1024 * 1024];
                long total = responseStart;
                long receivedThisResponse = 0;
                while (true)
                {
                    int read = await input.ReadAsync(buffer, timeout.Token);
                    if (read == 0) break;
                    total += read;
                    receivedThisResponse += read;
                    if (total > MaximumArchiveBytes)
                        throw new InvalidDataException("The application archive exceeds the download size limit.");
                    await output.WriteAsync(buffer.AsMemory(0, read), timeout.Token);
                    progress?.Report(new("Downloading application and dependencies…", total, totalLength));
                }
                await output.FlushAsync(timeout.Token);
                if (responseLength is long expectedChunk && receivedThisResponse != expectedChunk)
                    throw new EndOfStreamException("The application archive download was interrupted; resuming automatically.");
                if (totalLength is long expectedTotal && total != expectedTotal)
                    throw new EndOfStreamException("The application archive download was incomplete; resuming automatically.");
                return;
            }
            catch (HttpRequestException error) when (
                error.StatusCode == HttpStatusCode.RequestedRangeNotSatisfiable && offset > 0)
            {
                TryDeleteFile(target);
                TryDeleteFile(lengthManifest);
                if (attempt == maximumAttempts - 1) throw;
            }
            catch (Exception error) when (IsRetryable(error) && attempt < maximumAttempts - 1
                && !cancellationToken.IsCancellationRequested)
            {
                int delaySeconds = Math.Min(30, 1 << Math.Min(attempt, 5));
                progress?.Report(new(
                    $"Connection interrupted. Retrying automatically in {delaySeconds} seconds…",
                    File.Exists(target) ? new FileInfo(target).Length : 0,
                    ReadLengthManifest(lengthManifest)));
                await Task.Delay(TimeSpan.FromSeconds(delaySeconds), cancellationToken);
            }
        }
    }

    private static bool IsRetryable(Exception error)
    {
        if (error is HttpRequestException request && request.StatusCode is HttpStatusCode status)
            return status == HttpStatusCode.TooManyRequests || (int)status >= 500;
        return error is IOException or HttpRequestException or TaskCanceledException;
    }

    private static long? ReadLengthManifest(string path)
    {
        if (!File.Exists(path)) return null;
        return long.TryParse(File.ReadAllText(path), System.Globalization.NumberStyles.None,
            System.Globalization.CultureInfo.InvariantCulture, out long length) ? length : null;
    }

    private static async Task<HttpResponseMessage> GetArchiveResponseAsync(
        Uri initialUri,
        long? rangeStart,
        CancellationToken cancellationToken)
    {
        Uri current = initialUri;
        for (int redirects = 0; redirects <= 5; redirects++)
        {
            using HttpRequestMessage request = new(HttpMethod.Get, current);
            if (rangeStart is long start && start > 0)
                request.Headers.Range = new System.Net.Http.Headers.RangeHeaderValue(start, null);
            HttpResponseMessage response = await Client.SendAsync(
                request, HttpCompletionOption.ResponseHeadersRead, cancellationToken);

            if (response.StatusCode is HttpStatusCode.MovedPermanently
                or HttpStatusCode.Redirect
                or HttpStatusCode.SeeOther
                or HttpStatusCode.TemporaryRedirect
                or HttpStatusCode.PermanentRedirect)
            {
                Uri? location = response.Headers.Location;
                response.Dispose();
                if (location is null)
                    throw new HttpRequestException("The archive host returned an invalid redirect.");
                Uri next = location.IsAbsoluteUri ? location : new Uri(current, location);
                if (next.Scheme != Uri.UriSchemeHttps
                    || !string.IsNullOrEmpty(next.UserInfo))
                    throw new HttpRequestException("Archive redirects must remain on public HTTPS URLs.");
                current = next;
                continue;
            }

            response.EnsureSuccessStatusCode();
            return response;
        }

        throw new HttpRequestException("The archive host redirected too many times.");
    }

    private static async Task VerifyArchiveHashAsync(string archivePath, string expectedHash)
    {
        await using FileStream archive = new(
            archivePath, FileMode.Open, FileAccess.Read, FileShare.Read,
            1024 * 1024, FileOptions.Asynchronous | FileOptions.SequentialScan);
        string actualHash = Convert.ToHexString(await SHA256.HashDataAsync(archive));
        if (!actualHash.Equals(expectedHash, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Application archive SHA-256 verification failed.");
    }

    private static void ExtractVerifiedArchive(string archivePath, string stagingDirectory)
    {
        Directory.CreateDirectory(stagingDirectory);
        using FileStream file = new(archivePath, FileMode.Open, FileAccess.Read, FileShare.Read);
        using ZipArchive archive = new(file, ZipArchiveMode.Read);
        if (archive.Entries.Count is 0 or > MaximumArchiveEntries)
            throw new InvalidDataException("The application archive has an invalid number of entries.");

        string stageRoot = Path.GetFullPath(stagingDirectory);
        string stagePrefix = stageRoot.TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
        HashSet<string> entryNames = new(StringComparer.OrdinalIgnoreCase);
        long expandedBytes = 0;
        foreach (ZipArchiveEntry entry in archive.Entries)
        {
            string relativePath = ValidateEntryPath(entry);
            if (relativePath.Length == 0) continue;
            if (!entryNames.Add(relativePath))
                throw new InvalidDataException("The application archive contains duplicate paths.");
            expandedBytes = checked(expandedBytes + entry.Length);
            if (expandedBytes > MaximumExpandedBytes)
                throw new InvalidDataException("The application archive expands beyond the install size limit.");

            string destination = Path.GetFullPath(Path.Combine(stageRoot, relativePath));
            if (!destination.StartsWith(stagePrefix, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("The application archive contains an unsafe path.");
        }

        string root = Path.GetPathRoot(stageRoot)
            ?? throw new InvalidOperationException("Could not identify the staging drive.");
        DriveInfo drive = new(root);
        if (drive.AvailableFreeSpace < expandedBytes + MinimumFreeSpaceBytes)
            throw new IOException("There is not enough free disk space to extract the application archive.");

        foreach (ZipArchiveEntry entry in archive.Entries)
        {
            string relativePath = ValidateEntryPath(entry);
            if (relativePath.Length == 0) continue;
            string destination = Path.GetFullPath(Path.Combine(stageRoot, relativePath));
            if (entry.Name.Length == 0)
            {
                Directory.CreateDirectory(destination);
                continue;
            }

            Directory.CreateDirectory(Path.GetDirectoryName(destination)!);
            using Stream source = entry.Open();
            using FileStream target = new(
                destination, FileMode.CreateNew, FileAccess.Write, FileShare.None,
                1024 * 1024, FileOptions.SequentialScan);
            source.CopyTo(target, 1024 * 1024);
        }

    }

    private static string ValidateEntryPath(ZipArchiveEntry entry)
    {
        string rawPath = entry.FullName;
        if (rawPath.IndexOf('\0') >= 0)
            throw new InvalidDataException("The application archive contains an invalid path.");
        int unixFileType = (entry.ExternalAttributes >> 16) & 0xF000;
        FileAttributes windowsAttributes = (FileAttributes)entry.ExternalAttributes;
        if (unixFileType == 0xA000 || windowsAttributes.HasFlag(FileAttributes.ReparsePoint))
            throw new InvalidDataException("Symbolic links are not allowed in the application archive.");

        string normalized = rawPath.Replace('\\', '/');
        if (normalized.StartsWith('/') || Path.IsPathRooted(normalized))
            throw new InvalidDataException("The application archive contains an absolute path.");
        string[] segments = normalized.Split('/', StringSplitOptions.RemoveEmptyEntries);
        if (segments.Any(IsUnsafePathSegment))
            throw new InvalidDataException("The application archive contains an unsafe path.");
        return string.Join(Path.DirectorySeparatorChar, segments);
    }

    private static bool IsUnsafePathSegment(string segment)
    {
        string basename = segment.Split('.')[0];
        bool deviceName = basename.Equals("CON", StringComparison.OrdinalIgnoreCase)
            || basename.Equals("PRN", StringComparison.OrdinalIgnoreCase)
            || basename.Equals("AUX", StringComparison.OrdinalIgnoreCase)
            || basename.Equals("NUL", StringComparison.OrdinalIgnoreCase)
            || (basename.Length == 4
                && (basename.StartsWith("COM", StringComparison.OrdinalIgnoreCase)
                    || basename.StartsWith("LPT", StringComparison.OrdinalIgnoreCase))
                && basename[3] is >= '1' and <= '9');
        return segment is "." or ".."
            || segment.Contains(':')
            || segment.EndsWith('.') || segment.EndsWith(' ')
            || segment.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0
            || deviceName;
    }

    private static void EnsureInstallLayout(string root)
    {
        string[] requiredFiles =
        [
            Path.Combine(root, "SynbaiMusicStudio.exe"),
            Path.Combine(root, "synbai", "app.py"),
            Path.Combine(root, "runtime", "python", "python.exe"),
            Path.Combine(root, "runtime", "acestep-cpp", "build", "Release", "ace-server.exe")
        ];
        if (requiredFiles.Any(path => !File.Exists(path)))
            throw new InvalidDataException(
                "The archive is missing the full app, Python runtime, or C++ server.");
    }

    private static void EnsureInstallSpace(string applicationRoot)
    {
        string root = Path.GetPathRoot(Path.GetFullPath(applicationRoot))
            ?? throw new InvalidOperationException("Could not identify the installation drive.");
        string stageRoot = Path.GetPathRoot(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData))
            ?? throw new InvalidOperationException("Could not identify the staging drive.");
        if (!root.Equals(stageRoot, StringComparison.OrdinalIgnoreCase))
            throw new IOException("Staging and application folders must be on the same drive.");

        DriveInfo drive = new(root);
        if (drive.AvailableFreeSpace < MinimumFreeSpaceBytes)
            throw new IOException("There is not enough free disk space to install the application.");
    }

    private static void InstallStagedFiles(string stagingDirectory, string applicationRoot)
    {
        string stageRoot = Path.GetFullPath(stagingDirectory);
        string appRoot = Path.GetFullPath(applicationRoot);
        foreach (string source in Directory.EnumerateFiles(
                     stageRoot, "*", SearchOption.AllDirectories))
        {
            string relativePath = Path.GetRelativePath(stageRoot, source);
            if (relativePath.Equals("bootstrap.json", StringComparison.OrdinalIgnoreCase)
                || relativePath.Equals("SynbaiMusicStudioBootstrap.exe", StringComparison.OrdinalIgnoreCase))
                continue;

            string destination = Path.GetFullPath(Path.Combine(appRoot, relativePath));
            string appPrefix = appRoot.TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
            if (!destination.StartsWith(appPrefix, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("The staged app contains an unsafe destination path.");

            Directory.CreateDirectory(Path.GetDirectoryName(destination)!);
            if (File.Exists(destination))
                File.Replace(source, destination, null);
            else
                File.Move(source, destination);
        }
    }

    private static void TryDeleteFile(string path)
    {
        try
        {
            if (File.Exists(path)) File.Delete(path);
        }
        catch (IOException)
        {
        }
        catch (UnauthorizedAccessException)
        {
        }
    }

    private static void TryDeleteDirectory(string path)
    {
        try
        {
            if (Directory.Exists(path)) Directory.Delete(path, recursive: true);
        }
        catch (IOException)
        {
        }
        catch (UnauthorizedAccessException)
        {
        }
    }
}
