using System.Diagnostics;
using System.Drawing;

namespace Synbai.Launcher;

internal sealed class BootstrapForm : Form
{
    private readonly BootstrapConfig _config;
    private readonly string _applicationRoot;
    private readonly Label _status = new()
    {
        AutoSize = true,
        MaximumSize = new Size(640, 0),
        Text = "Ready to download the application and its runtime dependencies."
    };
    private readonly Label _amount = new() { AutoSize = true, Text = "The download can resume automatically if the connection is interrupted." };
    private readonly ProgressBar _progressBar = new() { Dock = DockStyle.Fill, Minimum = 0, Maximum = 1000, Style = ProgressBarStyle.Continuous };
    private readonly Button _download = new() { Text = "Download and install", AutoSize = true };
    private readonly Button _close = new() { Text = "Close", AutoSize = true, DialogResult = DialogResult.Cancel };
    private CancellationTokenSource? _activeDownload;
    private bool _running;
    private bool _installed;

    public BootstrapForm(BootstrapConfig config, string applicationRoot)
    {
        _config = config;
        _applicationRoot = applicationRoot;
        Text = "Synbai Music Studio setup";
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        MinimizeBox = true;
        ClientSize = new Size(700, 190);
        Padding = new Padding(20);

        TableLayoutPanel layout = new() { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 4 };
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 26));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.Controls.Add(_status, 0, 0);
        layout.Controls.Add(_amount, 0, 1);
        layout.Controls.Add(_progressBar, 0, 2);
        FlowLayoutPanel buttons = new() { AutoSize = true, FlowDirection = FlowDirection.RightToLeft, Dock = DockStyle.Fill };
        buttons.Controls.Add(_close);
        buttons.Controls.Add(_download);
        layout.Controls.Add(buttons, 0, 3);
        Controls.Add(layout);

        AcceptButton = _download;
        CancelButton = _close;
        _download.Click += async (_, _) => await DownloadAndInstallAsync();
        _close.Click += (_, _) =>
        {
            if (_running) _activeDownload?.Cancel();
            else Close();
        };
        Shown += async (_, _) => await DownloadAndInstallAsync();
        FormClosing += (_, _) => _activeDownload?.Cancel();
    }

    private async Task DownloadAndInstallAsync()
    {
        if (_running || _installed) return;
        _running = true;
        _activeDownload = new CancellationTokenSource();
        _download.Enabled = false;
        _close.Text = "Cancel";
        _progressBar.Style = ProgressBarStyle.Continuous;
        try
        {
            IProgress<ArchiveDownloadProgress> progress = new Progress<ArchiveDownloadProgress>(UpdateProgress);
            await ApplicationArchiveInstaller.DownloadAndInstallAsync(
                _config, _applicationRoot, progress, _activeDownload.Token);
            _status.Text = "Installation complete. Starting Synbai Music Studio…";
            _progressBar.Value = _progressBar.Maximum;
            string application = Path.Combine(_applicationRoot, "SynbaiMusicStudio.exe");
            Process.Start(new ProcessStartInfo(application)
            {
                WorkingDirectory = _applicationRoot,
                UseShellExecute = true
            });
            _installed = true;
            Close();
        }
        catch (OperationCanceledException) when (_activeDownload.IsCancellationRequested)
        {
            _status.Text = "Download paused. Reopen setup to resume from the saved partial archive.";
            _amount.Text = "Your downloaded data has been kept on this computer.";
        }
        catch (Exception error)
        {
            _status.Text = "The download stopped. Setup will resume automatically when you retry.";
            _amount.Text = error.Message;
        }
        finally
        {
            _activeDownload.Dispose();
            _activeDownload = null;
            _running = false;
            if (!_installed)
            {
                _download.Enabled = true;
                _download.Text = "Continue download";
                _close.Text = "Close";
            }
        }
    }

    private void UpdateProgress(ArchiveDownloadProgress update)
    {
        _status.Text = update.Status;
        if (update.TotalBytes is long total && total > 0)
        {
            _progressBar.Style = ProgressBarStyle.Continuous;
            double fraction = Math.Clamp((double)update.BytesReceived / total, 0, 1);
            _progressBar.Value = (int)Math.Round(fraction * _progressBar.Maximum);
            _amount.Text = $"{FormatBytes(update.BytesReceived)} of {FormatBytes(total)} ({fraction:P0})";
        }
        else
        {
            _progressBar.Style = ProgressBarStyle.Marquee;
            _amount.Text = "Preparing download…";
        }
    }

    private static string FormatBytes(long bytes)
    {
        double gib = bytes / (1024d * 1024d * 1024d);
        return $"{gib:0.00} GiB";
    }
}
