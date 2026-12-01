using System.Diagnostics;
using System.Drawing;
using System.Net.Http;
using System.Net.Sockets;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace Synbai.Launcher;

internal sealed class MainForm : Form
{
    private static readonly TimeSpan StartupTimeout = TimeSpan.FromMinutes(2);

    private readonly string _applicationRoot;
    private readonly string _pythonPath;
    private readonly CancellationTokenSource _shutdown = new();
    private readonly object _logLock = new();
    private readonly TabControl _tabs = new() { Dock = DockStyle.Fill, Visible = false };
    private readonly WebView2 _pythonWebView = new() { Dock = DockStyle.Fill };
    private readonly WebView2 _cppWebView = new() { Dock = DockStyle.Fill };
    private readonly Panel _startupPanel = new() { Dock = DockStyle.Fill };
    private readonly Button _downloadButton = new()
    {
        Text = "Descarcă modele / workflow",
        AutoSize = true,
        Anchor = AnchorStyles.Top | AnchorStyles.Right,
        Margin = new Padding(8)
    };
    private readonly Label _statusLabel = new()
    {
        AutoSize = true,
        Anchor = AnchorStyles.None,
        Font = new Font("Segoe UI", 12),
        Text = "Se pornește Synbai Music Studio..."
    };

    private Process? _backend;
    private Process? _ggufBackend;
    private StreamWriter? _logWriter;
    private string _logPath = "";
    private int _port;
    private int? _ggufPort;

    public MainForm(string applicationRoot, string pythonPath)
    {
        _applicationRoot = applicationRoot;
        _pythonPath = pythonPath;
        Text = "Synbai Music Studio";
        MinimumSize = new Size(960, 640);
        StartPosition = FormStartPosition.CenterScreen;
        WindowState = FormWindowState.Maximized;
        AutoScaleMode = AutoScaleMode.Dpi;

        _startupPanel.BackColor = Color.FromArgb(248, 249, 252);
        _startupPanel.Controls.Add(_statusLabel);
        _startupPanel.Resize += (_, _) => CenterStatusLabel();
        TabPage pythonTab = new("Gradio / Python");
        pythonTab.Controls.Add(_pythonWebView);
        TabPage cppTab = new("ace-server C++ WebUI");
        cppTab.Controls.Add(_cppWebView);
        _tabs.TabPages.Add(pythonTab);
        _tabs.TabPages.Add(cppTab);
        Panel toolbar = new() { Dock = DockStyle.Top, Height = 44, Padding = new Padding(8), BackColor = Color.FromArgb(238, 241, 247) };
        _downloadButton.Click += (_, _) => OpenModelDownloadPage();
        toolbar.Controls.Add(_downloadButton);
        _tabs.Controls.Add(toolbar);
        Controls.Add(_tabs);
        Controls.Add(_startupPanel);

        Shown += async (_, _) => await StartDesktopAsync();
        FormClosing += (_, _) => StopBackend();
    }

    private static void OpenModelDownloadPage()
    {
        Process.Start(new ProcessStartInfo
        {
            FileName = "https://civitai.com/models/2370592/ace-step-15-xl-song-lyrics-album-cover-video-publisher-all-in-one-workflow",
            UseShellExecute = true
        });
    }

    private async Task StartDesktopAsync()
    {
        try
        {
            string localAppData = Environment.GetFolderPath(
                Environment.SpecialFolder.LocalApplicationData);
            InitializeLogging(localAppData);
            SetStatus("Se pornește motorul audio...");
            string? ggufApiUrl = await TryStartGgufBackendAsync(localAppData, _shutdown.Token);
            _port = ReserveLoopbackPort();
            StartBackend(ggufApiUrl);
            await WaitForServerAsync(
                _backend!,
                new Uri($"http://127.0.0.1:{_port}/"),
                _shutdown.Token);

            SetStatus("Se încarcă interfața...");
            string webViewData = Path.Combine(localAppData, "SynbaiMusic", "WebView2");
            Directory.CreateDirectory(webViewData);
            _pythonWebView.CreationProperties = new CoreWebView2CreationProperties
            {
                UserDataFolder = webViewData
            };
            _cppWebView.CreationProperties = new CoreWebView2CreationProperties
            {
                UserDataFolder = webViewData
            };
            await LoadWebViewAsync(_pythonWebView, new Uri($"http://127.0.0.1:{_port}/"));
            if (_ggufPort is int cppPort)
                await LoadWebViewAsync(_cppWebView, new Uri($"http://127.0.0.1:{cppPort}/"));
            else
                await ShowCppUnavailableAsync(_cppWebView);

            _startupPanel.Visible = false;
            _tabs.Visible = true;
            _tabs.BringToFront();
        }
        catch (OperationCanceledException) when (_shutdown.IsCancellationRequested)
        {
        }
        catch (Exception error)
        {
            if (IsDisposed || _shutdown.IsCancellationRequested) return;
            SetStatus("Synbai Music Studio nu a putut porni.");
            MessageBox.Show(
                $"{error.Message}\n\nLog: {_logPath}",
                "Synbai Music Studio", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    private async Task<string?> TryStartGgufBackendAsync(
        string localAppData,
        CancellationToken cancellationToken)
    {
        string bundledRuntimeDirectory = Path.Combine(
            _applicationRoot, "runtime", "acestep-cpp", "build", "Release");
        string installedRuntimeDirectory = Path.Combine(
            localAppData, "SynbaiMusic", "runtime", "acestep-cpp", "build", "Release");
        string runtimeDirectory = File.Exists(Path.Combine(bundledRuntimeDirectory, "ace-server.exe"))
            ? bundledRuntimeDirectory : installedRuntimeDirectory;
        string executable = Path.Combine(runtimeDirectory, "ace-server.exe");
        string modelsDirectory = Path.Combine(
            localAppData, "SynbaiMusic", "models", "gguf-q8");
        string[] requiredModels =
        [
            "acestep-5Hz-lm-4B-Q8_0.gguf",
            "acestep-v15-turbo-Q8_0.gguf",
            "Qwen3-Embedding-0.6B-Q8_0.gguf",
            "vae-BF16.gguf"
        ];

        string[] missingModels = requiredModels
            .Where(name => !File.Exists(Path.Combine(modelsDirectory, name)))
            .ToArray();
        if (!File.Exists(executable) || missingModels.Length > 0)
        {
            string reason = !File.Exists(executable)
                ? $"GGUF runtime not found: {executable}"
                : $"GGUF model files missing: {string.Join(", ", missingModels)}";
            AppendLog(reason);
            MessageBox.Show(
                $"{reason}\n\nThe existing Python backend will remain available.\nLog: {_logPath}",
                "GGUF backend unavailable", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return null;
        }

        try
        {
            _ggufPort = ReserveLoopbackPort();
            StartGgufBackend(executable, runtimeDirectory, modelsDirectory, _ggufPort.Value);
            await WaitForServerAsync(
                _ggufBackend!,
                new Uri($"http://127.0.0.1:{_ggufPort.Value}/health"),
                cancellationToken);
            return $"http://127.0.0.1:{_ggufPort.Value}";
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception error)
        {
            AppendLog($"GGUF backend unavailable: {error}");
            StopProcess(ref _ggufBackend);
            MessageBox.Show(
                $"The GGUF backend could not start: {error.Message}\n\n" +
                $"The existing Python backend will remain available.\nLog: {_logPath}",
                "GGUF backend unavailable", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return null;
        }
    }

    private static async Task ShowCppUnavailableAsync(WebView2 webView)
    {
        await webView.EnsureCoreWebView2Async();
        webView.CoreWebView2.NavigateToString(
            "<!doctype html><meta charset=\"utf-8\"><title>ace-server unavailable</title>" +
            "<style>body{font:16px Segoe UI,sans-serif;margin:3rem;color:#242832}" +
            "main{max-width:48rem;margin:auto}</style><main><h1>ace-server C++ WebUI</h1>" +
            "<p>Motorul C++ sau modelele GGUF nu sunt instalate. Interfața Gradio / Python rămâne disponibilă în cealaltă filă.</p></main>");
        webView.Visible = true;
    }

    private void StartGgufBackend(
        string executable,
        string runtimeDirectory,
        string modelsDirectory,
        int port)
    {
        ProcessStartInfo startInfo = new(executable)
        {
            WorkingDirectory = runtimeDirectory,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true
        };
        startInfo.ArgumentList.Add("--models");
        startInfo.ArgumentList.Add(modelsDirectory);
        startInfo.ArgumentList.Add("--host");
        startInfo.ArgumentList.Add("127.0.0.1");
        startInfo.ArgumentList.Add("--port");
        startInfo.ArgumentList.Add(port.ToString());

        _ggufBackend = new Process { StartInfo = startInfo, EnableRaisingEvents = true };
        _ggufBackend.OutputDataReceived += (_, args) => AppendLog(args.Data);
        _ggufBackend.ErrorDataReceived += (_, args) => AppendLog(args.Data);
        if (!_ggufBackend.Start())
            throw new InvalidOperationException("The GGUF server process did not start.");
        _ggufBackend.BeginOutputReadLine();
        _ggufBackend.BeginErrorReadLine();
    }

    private static async Task LoadWebViewAsync(WebView2 webView, Uri source)
    {
        await webView.EnsureCoreWebView2Async();
        webView.CoreWebView2.Settings.IsZoomControlEnabled = true;
        webView.CoreWebView2.Settings.AreDefaultContextMenusEnabled = true;
        webView.Source = source;
        webView.Visible = true;
    }

    private void InitializeLogging(string localAppData)
    {
        string logDirectory = Path.Combine(
            localAppData, "SynbaiMusic", "logs");
        Directory.CreateDirectory(logDirectory);
        _logPath = Path.Combine(logDirectory, $"desktop-{DateTime.Now:yyyyMMdd-HHmmss}.log");
        _logWriter = new StreamWriter(new FileStream(
            _logPath, FileMode.Create, FileAccess.Write, FileShare.ReadWrite))
        {
            AutoFlush = true
        };
    }

    private void StartBackend(string? ggufApiUrl)
    {

        ProcessStartInfo startInfo = new(_pythonPath)
        {
            WorkingDirectory = _applicationRoot,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true
        };
        startInfo.ArgumentList.Add("-m");
        startInfo.ArgumentList.Add("synbai.app");
        startInfo.ArgumentList.Add("--host");
        startInfo.ArgumentList.Add("127.0.0.1");
        startInfo.ArgumentList.Add("--port");
        startInfo.ArgumentList.Add(_port.ToString());
        startInfo.Environment.Remove("ACESTEP_GGUF_API_URL");
        if (ggufApiUrl is not null)
            startInfo.Environment["ACESTEP_GGUF_API_URL"] = ggufApiUrl;

        _backend = new Process { StartInfo = startInfo, EnableRaisingEvents = true };
        _backend.OutputDataReceived += (_, args) => AppendLog(args.Data);
        _backend.ErrorDataReceived += (_, args) => AppendLog(args.Data);
        if (!_backend.Start())
            throw new InvalidOperationException("Procesul serverului Synbai nu a pornit.");
        _backend.BeginOutputReadLine();
        _backend.BeginErrorReadLine();
    }

    private async Task WaitForServerAsync(
        Process backend,
        Uri healthUri,
        CancellationToken cancellationToken)
    {
        using HttpClient client = new() { Timeout = TimeSpan.FromSeconds(2) };
        Stopwatch timer = Stopwatch.StartNew();

        while (timer.Elapsed < StartupTimeout)
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (backend.HasExited)
            {
                throw new InvalidOperationException(
                    $"Server process exited during startup (code {backend.ExitCode}).");
            }

            try
            {
                using HttpResponseMessage response = await client.GetAsync(healthUri, cancellationToken);
                if (response.IsSuccessStatusCode)
                    return;
            }
            catch (HttpRequestException)
            {
            }
            catch (TaskCanceledException) when (!cancellationToken.IsCancellationRequested)
            {
            }

            await Task.Delay(500, cancellationToken);
        }

        throw new TimeoutException(
            $"Interfața Synbai nu a răspuns în {StartupTimeout.TotalMinutes:0} minute.");
    }

    private void StopBackend()
    {
        _shutdown.Cancel();
        StopProcess(ref _ggufBackend);
        StopProcess(ref _backend);

        lock (_logLock)
        {
            _logWriter?.Dispose();
            _logWriter = null;
        }
    }

    private static void StopProcess(ref Process? process)
    {
        if (process is null) return;
        try
        {
            if (!process.HasExited)
            {
                process.Kill(entireProcessTree: true);
                process.WaitForExit(5000);
            }
        }
        catch (InvalidOperationException)
        {
        }
        catch (System.ComponentModel.Win32Exception)
        {
        }
        finally
        {
            process.Dispose();
            process = null;
        }
    }

    private void AppendLog(string? line)
    {
        if (string.IsNullOrEmpty(line)) return;
        lock (_logLock)
        {
            _logWriter?.WriteLine(line);
        }
    }

    private void SetStatus(string text)
    {
        if (InvokeRequired)
        {
            BeginInvoke(new Action(() => SetStatus(text)));
            return;
        }

        _statusLabel.Text = text;
        CenterStatusLabel();
    }

    private void CenterStatusLabel()
    {
        _statusLabel.Left = Math.Max(0, (_startupPanel.ClientSize.Width - _statusLabel.Width) / 2);
        _statusLabel.Top = Math.Max(0, (_startupPanel.ClientSize.Height - _statusLabel.Height) / 2);
    }

    private static int ReserveLoopbackPort()
    {
        using TcpListener listener = new(System.Net.IPAddress.Loopback, 0);
        listener.Start();
        return ((System.Net.IPEndPoint)listener.LocalEndpoint).Port;
    }
}
