using System.Diagnostics;
using System.Text.Json;

namespace Synbai.Launcher;

internal sealed record BootstrapArchivePart(string Url, string Sha256, long Size);

internal sealed record BootstrapConfig(
    string ApplicationArchiveUrl,
    string ApplicationArchiveSha256,
    List<BootstrapArchivePart>? ApplicationArchiveParts = null);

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
            Path.Combine(root, "runtime", "python", "python.exe"),
            Path.Combine(root, "runtime", "python.exe"),
            Path.Combine(root, "python_embeded", "python.exe"),
        ];

        return candidates.FirstOrDefault(File.Exists);
    }

    private static void RunBootstrapFallback()
    {
        string packageRoot = AppContext.BaseDirectory;
        BootstrapConfig? config = LoadConfig(Path.Combine(packageRoot, "bootstrap.json"));
        if (!IsConfigured(config))
        {
            MessageBox.Show(
                "The full application archive is not configured. Check the release archive URL and SHA-256 settings.",
                "Synbai Music Studio", MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }

        try
        {
            using BootstrapForm form = new(config!, ResolveInstallRoot(packageRoot));
            Application.Run(form);
        }
        catch (Exception error)
        {
            MessageBox.Show(error.Message, "Instalarea a eșuat", MessageBoxButtons.OK,
                MessageBoxIcon.Error);
        }
    }

    private static string ResolveInstallRoot(string packageRoot)
    {
        // MSIX package files are read-only. Keep the downloaded application in a
        // writable per-user directory while leaving the Store launcher in its package.
        if (packageRoot.Contains("\\WindowsApps\\", StringComparison.OrdinalIgnoreCase))
        {
            return Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "SynbaiMusic", "app");
        }

        return packageRoot;
    }

    private static BootstrapConfig? LoadConfig(string path)
    {
        if (!File.Exists(path)) return null;
        return JsonSerializer.Deserialize<BootstrapConfig>(File.ReadAllText(path),
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
    }

    private static bool IsConfigured(BootstrapConfig? config)
    {
        if (config?.ApplicationArchiveSha256 is not { Length: 64 } hash
            || !hash.All(Uri.IsHexDigit))
            return false;

        if (config.ApplicationArchiveParts is { Count: > 0 } parts)
        {
            const long maximumPartBytes = 2L * 1024 * 1024 * 1024 - 1;
            return string.IsNullOrWhiteSpace(config.ApplicationArchiveUrl)
                && parts.Count <= 16
                && parts.All(part => part.Size is > 0 and <= maximumPartBytes
                    && part.Sha256 is { Length: 64 } partHash
                    && partHash.All(Uri.IsHexDigit)
                    && IsPublicHttpsUrl(part.Url));
        }

        return IsPublicHttpsUrl(config.ApplicationArchiveUrl);
    }

    private static bool IsPublicHttpsUrl(string value)
    {
        return Uri.TryCreate(value, UriKind.Absolute, out Uri? uri)
            && uri.Scheme == Uri.UriSchemeHttps
            && string.IsNullOrEmpty(uri.UserInfo)
            && string.IsNullOrEmpty(uri.Query)
            && string.IsNullOrEmpty(uri.Fragment);
    }

    private static void Start(string fileName, string arguments, string workingDirectory)
    {
        Process.Start(new ProcessStartInfo(fileName, arguments) {
            WorkingDirectory = workingDirectory,
            UseShellExecute = true
        });
    }
}
