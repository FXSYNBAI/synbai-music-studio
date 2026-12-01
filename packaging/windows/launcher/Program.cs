using System.Diagnostics;
using System.Text.Json;

namespace Synbai.Launcher;

internal sealed record BootstrapConfig(
    string ApplicationArchiveUrl,
    string ApplicationArchiveSha256,
    string InstallDirectory = "");

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        try
        {
            Run();
        }
        catch (Exception error)
        {
            string logPath = WriteLauncherLog(error);
            MessageBox.Show($"Synbai Music Studio nu a putut porni.\n\n{error.Message}\n\nLog: {logPath}",
                "Synbai Music Studio", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    private static void Run()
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

    private static string WriteLauncherLog(Exception error)
    {
        string directory = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "SynbaiMusic", "logs");
        Directory.CreateDirectory(directory);
        string path = Path.Combine(directory, "launcher.log");
        File.AppendAllText(path, $"[{DateTimeOffset.Now:O}] {error}\n\n");
        return path;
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

        string installRoot = ResolveInstallDirectory(config!);
        using BootstrapProgressForm progress = new(config!, installRoot);
        if (progress.ShowDialog() != DialogResult.OK)
        {
            if (progress.Error is not null)
                MessageBox.Show(progress.Error.Message, "Instalarea a eșuat", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return;
        }
        try
        {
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
            && Uri.TryCreate(config.ApplicationArchiveUrl, UriKind.Absolute, out Uri? uri)
            && uri.Scheme == Uri.UriSchemeHttps
            && config.ApplicationArchiveSha256 is { Length: 64 }
            && config.ApplicationArchiveSha256.All(Uri.IsHexDigit)
            && (string.IsNullOrWhiteSpace(config.InstallDirectory)
                || Path.IsPathFullyQualified(Environment.ExpandEnvironmentVariables(config.InstallDirectory)));
    }

    private static string ResolveInstallDirectory(BootstrapConfig config)
    {
        return string.IsNullOrWhiteSpace(config.InstallDirectory)
            ? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "SynbaiMusicStudio")
            : Environment.ExpandEnvironmentVariables(config.InstallDirectory);
    }

    private static void Start(string fileName, string arguments, string workingDirectory)
    {
        Process.Start(new ProcessStartInfo(fileName, arguments) {
            WorkingDirectory = workingDirectory,
            UseShellExecute = true
        });
    }
}
