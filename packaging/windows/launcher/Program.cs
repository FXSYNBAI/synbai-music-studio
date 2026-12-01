using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;

namespace Synbai.Launcher;

internal sealed record BootstrapConfig(string RuntimeInstallerUrl, string RuntimeInstallerSha256);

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
            "Synbai Music Studio trebuie să descarce runtime-ul. Continui?",
            "Instalare runtime", MessageBoxButtons.YesNo, MessageBoxIcon.Question);
        if (consent != DialogResult.Yes) return;

        try
        {
            string installer = DownloadVerifiedAsync(config!).GetAwaiter().GetResult();
            Start(installer, "", root);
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
            && Uri.TryCreate(config.RuntimeInstallerUrl, UriKind.Absolute, out Uri? uri)
            && uri.Scheme == Uri.UriSchemeHttps
            && config.RuntimeInstallerSha256 is { Length: 64 };
    }

    private static async Task<string> DownloadVerifiedAsync(BootstrapConfig config)
    {
        string target = Path.Combine(Path.GetTempPath(), "SynbaiRuntimeSetup.exe");
        using HttpClient client = new();
        byte[] content = await client.GetByteArrayAsync(config.RuntimeInstallerUrl);
        string actual = Convert.ToHexString(SHA256.HashData(content));
        if (!actual.Equals(config.RuntimeInstallerSha256, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Verificarea SHA-256 a runtime-ului a eșuat.");
        await File.WriteAllBytesAsync(target, content);
        return target;
    }

    private static void Start(string fileName, string arguments, string workingDirectory)
    {
        Process.Start(new ProcessStartInfo(fileName, arguments) {
            WorkingDirectory = workingDirectory,
            UseShellExecute = true
        });
    }
}
