using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;

namespace Synbai.Launcher;

internal sealed record BootstrapConfig(string RuntimeInstallerUrl, string RuntimeInstallerSha256);

internal static class Program
{
    [STAThread]
    private static async Task Main()
    {
        ApplicationConfiguration.Initialize();
        string root = AppContext.BaseDirectory;
        string python = Path.Combine(root, "runtime", "python.exe");
        if (File.Exists(python))
        {
            Start(python, "-m synbai.app", root);
            return;
        }

        BootstrapConfig? config = LoadConfig(Path.Combine(root, "bootstrap.json"));
        if (!IsConfigured(config))
        {
            MessageBox.Show(
                "Runtime-ul SYNBAI nu este încă instalat. Acesta este un build intern; " +
                "configurează bootstrap.json înainte de distribuție.",
                "Synbai Music Studio", MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }

        DialogResult consent = MessageBox.Show(
            "Synbai Music Studio trebuie să descarce runtime-ul. Continui?",
            "Instalare runtime", MessageBoxButtons.YesNo, MessageBoxIcon.Question);
        if (consent != DialogResult.Yes) return;

        try
        {
            string installer = await DownloadVerifiedAsync(config!);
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
            && config.RuntimeInstallerSha256.Length == 64;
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
