using System.Diagnostics;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;

namespace Synbai.Launcher;

internal sealed record BootstrapConfig(
    string PayloadUrl,
    string PayloadSha256,
    string InstallDirectory = "");

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        ApplicationConfiguration.Initialize();

        using Mutex singleInstance = new(false, @"Local\SynbaiMusicStudio", out bool firstInstance);
        if (!firstInstance)
        {
            MessageBox.Show("Synbai Music Studio este deja pornit.", "Synbai Music Studio",
                MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }

        string? applicationRoot = FindApplicationRoot(AppContext.BaseDirectory);
        if (applicationRoot is not null)
        {
            string python = FindPython(applicationRoot);
            Application.Run(new MainForm(applicationRoot, python));
            return;
        }

        RunBootstrapFallback();
    }

    private static string? FindApplicationRoot(string startDirectory)
    {
        DirectoryInfo? directory = new(startDirectory);
        for (int depth = 0; directory is not null && depth < 10; depth++, directory = directory.Parent)
        {
            string appEntryPoint = Path.Combine(directory.FullName, "synbai", "app.py");
            if (File.Exists(appEntryPoint) && TryFindPython(directory.FullName) is not null)
                return directory.FullName;
        }

        return null;
    }

    private static string FindPython(string root)
    {
        return TryFindPython(root)
            ?? throw new FileNotFoundException("Nu am găsit runtime-ul Python al aplicației.");
    }

    private static string? TryFindPython(string root)
    {
        string[] candidates =
        [
            Path.Combine(root, ".venv", "cu132", "Scripts", "python.exe"),
            Path.Combine(root, ".venv", "Scripts", "python.exe"),
            Path.Combine(root, "runtime", "python.exe"),
            Path.Combine(root, "python_embeded", "python.exe"),
        ];

        return candidates.FirstOrDefault(File.Exists);
    }

    private static void RunBootstrapFallback()
    {
        string root = AppContext.BaseDirectory;
        BootstrapConfig? config = LoadConfig(Path.Combine(root, "bootstrap.json"));
        if (!IsConfigured(config))
        {
            MessageBox.Show(
                "Runtime-ul SYNBAI nu este instalat sau pachetul aplicației este incomplet.",
                "Synbai Music Studio", MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }

        DialogResult consent = MessageBox.Show(
            "Synbai Music Studio va descărca pachetul complet de pe server și îl va instala local. Continui?",
            "Instalare Synbai Music Studio", MessageBoxButtons.YesNo, MessageBoxIcon.Question);
        if (consent != DialogResult.Yes) return;

        try
        {
            string installRoot = ResolveInstallDirectory(config!);
            string archive = DownloadVerifiedAsync(config!).GetAwaiter().GetResult();
            ExtractVerifiedArchive(archive, installRoot);
            string launcher = Path.Combine(installRoot, "SynbaiMusicStudio.exe");
            if (!File.Exists(launcher))
                throw new FileNotFoundException("Pachetul descărcat nu conține launcherul SynbaiMusicStudio.exe.");
            Start(launcher, "", installRoot);
        }
        catch (Exception error)
        {
            MessageBox.Show(error.Message, "Instalarea a eșuat", MessageBoxButtons.OK,
                MessageBoxIcon.Error);
        }
    }

    private static BootstrapConfig? LoadConfig(string path)
    {
        if (!File.Exists(path)) return null;
        return JsonSerializer.Deserialize<BootstrapConfig>(File.ReadAllText(path),
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
    }

    private static bool IsConfigured(BootstrapConfig? config)
    {
        return config is not null
            && Uri.TryCreate(config.PayloadUrl, UriKind.Absolute, out Uri? uri)
            && uri.Scheme == Uri.UriSchemeHttps
            && config.PayloadSha256 is { Length: 64 }
            && (string.IsNullOrWhiteSpace(config.InstallDirectory)
                || Path.IsPathFullyQualified(config.InstallDirectory));
    }

    private static string ResolveInstallDirectory(BootstrapConfig config)
    {
        return string.IsNullOrWhiteSpace(config.InstallDirectory)
            ? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "SynbaiMusicStudio")
            : Environment.ExpandEnvironmentVariables(config.InstallDirectory);
    }

    private static async Task<string> DownloadVerifiedAsync(BootstrapConfig config)
    {
        string target = Path.Combine(Path.GetTempPath(), $"SynbaiMusicStudio-{Guid.NewGuid():N}.zip");
        using HttpClient client = new() { Timeout = TimeSpan.FromHours(2) };
        using HttpResponseMessage response = await client.GetAsync(config.PayloadUrl,
            HttpCompletionOption.ResponseHeadersRead);
        response.EnsureSuccessStatusCode();
        await using Stream input = await response.Content.ReadAsStreamAsync();
        await using FileStream output = File.Create(target);
        using IncrementalHash hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] buffer = new byte[1024 * 1024];
        int read;
        while ((read = await input.ReadAsync(buffer)) > 0)
        {
            await output.WriteAsync(buffer.AsMemory(0, read));
            hash.AppendData(buffer, 0, read);
        }
        await output.FlushAsync();
        string actual = Convert.ToHexString(hash.GetHashAndReset());
        if (!actual.Equals(config.PayloadSha256, StringComparison.OrdinalIgnoreCase))
        {
            File.Delete(target);
            throw new InvalidDataException("Verificarea SHA-256 a pachetului a eșuat.");
        }
        return target;
    }

    private static void ExtractVerifiedArchive(string archivePath, string destination)
    {
        Directory.CreateDirectory(destination);
        string fullDestination = Path.GetFullPath(destination) + Path.DirectorySeparatorChar;
        using ZipArchive archive = ZipFile.OpenRead(archivePath);
        foreach (ZipArchiveEntry entry in archive.Entries)
        {
            string target = Path.GetFullPath(Path.Combine(destination, entry.FullName));
            if (!target.StartsWith(fullDestination, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Arhiva conține o cale invalidă.");
        }
        ZipFile.ExtractToDirectory(archivePath, destination, overwriteFiles: true);
        File.Delete(archivePath);
    }

    private static void Start(string fileName, string arguments, string workingDirectory)
    {
        Process.Start(new ProcessStartInfo(fileName, arguments) {
            WorkingDirectory = workingDirectory,
            UseShellExecute = true
        });
    }
}
