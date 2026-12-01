using System.Globalization;

namespace Synbai.Launcher;

internal sealed class BootstrapProgressForm : Form
{
    private readonly BootstrapConfig _config;
    private readonly string _destination;
    private readonly Label _phase = new() { AutoSize = true, Text = "Se pregătește..." };
    private readonly Label _stats = new() { AutoSize = true };
    private readonly ProgressBar _bar = new() { Minimum = 0, Maximum = 100, Dock = DockStyle.Top, Height = 24 };
    private readonly Button _cancel = new() { Text = "Anulează", AutoSize = true };
    private readonly CancellationTokenSource _cts = new();
    public Exception? Error { get; private set; }

    public BootstrapProgressForm(BootstrapConfig config, string destination)
    {
        _config = config; _destination = destination;
        Text = "Instalare Synbai Music Studio"; Width = 560; Height = 190;
        StartPosition = FormStartPosition.CenterScreen; FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false; MinimizeBox = false;
        var layout = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(18), RowCount = 4 };
        layout.RowStyles.Add(new(SizeType.AutoSize)); layout.RowStyles.Add(new(SizeType.AutoSize));
        layout.RowStyles.Add(new(SizeType.AutoSize)); layout.RowStyles.Add(new(SizeType.AutoSize));
        layout.Controls.Add(_phase, 0, 0); layout.Controls.Add(_bar, 0, 1); layout.Controls.Add(_stats, 0, 2);
        layout.Controls.Add(_cancel, 0, 3); Controls.Add(layout); _cancel.Click += (_, _) => _cts.Cancel();
        Shown += async (_, _) => await InstallAsync();
    }

    private async Task InstallAsync()
    {
        try
        {
            var progress = new Progress<ApplicationArchiveInstaller.InstallProgress>(UpdateProgress);
            await ApplicationArchiveInstaller.InstallAsync(_config, _destination, progress, _cts.Token);
            _phase.Text = "Instalare finalizată. Se pornește aplicația..."; _cancel.Enabled = false;
            DialogResult = DialogResult.OK;
        }
        catch (OperationCanceledException) { Error = new OperationCanceledException("Instalarea a fost anulată."); DialogResult = DialogResult.Cancel; }
        catch (Exception error) { Error = error; DialogResult = DialogResult.Abort; }
    }

    private void UpdateProgress(ApplicationArchiveInstaller.InstallProgress value)
    {
        _phase.Text = value.Phase switch { "download" => "Se descarcă pachetul complet...", "verify" => "Se verifică SHA-256...", "extract" => "Se extrage și se instalează...", _ => value.Phase };
        if (value.TotalBytes is long total && total > 0) _bar.Value = Math.Clamp((int)(value.Bytes * 100 / total), 0, 100);
        _stats.Text = value.TotalBytes is long t ? $"{Format(value.Bytes)} / {Format(t)}  ·  {Format(value.BytesPerSecond)}/s" : "Se inițializează...";
    }

    private static string Format(double bytes) => bytes >= 1024 * 1024 ? (bytes / 1024 / 1024).ToString("0.0", CultureInfo.InvariantCulture) + " MB" : (bytes / 1024).ToString("0", CultureInfo.InvariantCulture) + " KB";
}
