using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("轻映压缩")]
[assembly: AssemblyDescription("FFmpeg 本地视频压缩与水印桌面应用启动器")]
[assembly: AssemblyProduct("轻映压缩 Video Compressor")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: AssemblyFileVersion("1.0.0.0")]

internal static class Launcher
{
    [STAThread]
    private static int Main(string[] args)
    {
        bool checkMode = args.Length > 0 && string.Equals(args[0], "--check", StringComparison.OrdinalIgnoreCase);
        string baseDir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location) ?? Environment.CurrentDirectory;
        string appScript = Path.Combine(baseDir, "app.py");

        if (!File.Exists(appScript))
        {
            return Fail("未找到主程序文件 app.py。\n请确保「轻映压缩.exe」位于项目根目录中。\n路径：" + appScript, checkMode);
        }

        string python = FindPython();
        if (python == null)
        {
            return Fail(
                "未检测到可用的 Python 3.10+（需包含 tkinter）。\n\n" +
                "请安装官方 Python 3.10 或更高版本（勾选 tcl/tk），然后重试。",
                checkMode);
        }

        string runner = ResolveGuiRunner(python);
        if (checkMode)
        {
            Console.WriteLine("APP=" + appScript);
            Console.WriteLine("PYTHON=" + python);
            Console.WriteLine("RUNNER=" + runner);
            return 0;
        }

        try
        {
            var psi = new ProcessStartInfo
            {
                FileName = runner,
                Arguments = "-B -X utf8 \"" + appScript + "\"",
                WorkingDirectory = baseDir,
                UseShellExecute = false,
                CreateNoWindow = true
            };
            psi.EnvironmentVariables["PYTHONDONTWRITEBYTECODE"] = "1";
            psi.EnvironmentVariables["PYTHONUTF8"] = "1";
            Process.Start(psi);
            return 0;
        }
        catch (Exception ex)
        {
            return Fail("启动「轻映压缩」失败：\n" + ex.Message, false);
        }
    }

    private static string ResolveGuiRunner(string python)
    {
        string fileName = Path.GetFileName(python);
        if (string.Equals(fileName, "python.exe", StringComparison.OrdinalIgnoreCase))
        {
            string dir = Path.GetDirectoryName(python);
            if (!string.IsNullOrEmpty(dir))
            {
                string pythonw = Path.Combine(dir, "pythonw.exe");
                if (File.Exists(pythonw))
                {
                    return pythonw;
                }
            }
        }
        return python;
    }

    private static string FindPython()
    {
        var candidates = new List<string>();
        string localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        string programFiles = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
        string windowsDir = Environment.GetFolderPath(Environment.SpecialFolder.Windows);

        if (!string.IsNullOrEmpty(localAppData))
        {
            candidates.Add(Path.Combine(localAppData, "Python", "pythoncore-3.14-64", "python.exe"));
            candidates.Add(Path.Combine(localAppData, "Python", "bin", "python.exe"));
            candidates.Add(Path.Combine(localAppData, "Programs", "Python", "Python314", "python.exe"));
            candidates.Add(Path.Combine(localAppData, "Programs", "Python", "Python313", "python.exe"));
            candidates.Add(Path.Combine(localAppData, "Programs", "Python", "Python312", "python.exe"));
            candidates.Add(Path.Combine(localAppData, "Programs", "Python", "Python311", "python.exe"));
            candidates.Add(Path.Combine(localAppData, "Programs", "Python", "Python310", "python.exe"));
        }

        if (!string.IsNullOrEmpty(programFiles))
        {
            candidates.Add(Path.Combine(programFiles, "Python314", "python.exe"));
            candidates.Add(Path.Combine(programFiles, "Python313", "python.exe"));
            candidates.Add(Path.Combine(programFiles, "Python312", "python.exe"));
        }

        candidates.Add(@"C:\Python314\python.exe");
        candidates.Add(@"C:\Python313\python.exe");
        candidates.Add(@"C:\Python312\python.exe");

        if (!string.IsNullOrEmpty(windowsDir))
        {
            candidates.Add(Path.Combine(windowsDir, "py.exe"));
        }

        string pathEnv = Environment.GetEnvironmentVariable("PATH") ?? string.Empty;
        foreach (string rawDir in pathEnv.Split(';'))
        {
            string dir = rawDir.Trim().Trim('"');
            if (string.IsNullOrEmpty(dir) || dir.IndexOf("WindowsApps", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                continue;
            }
            candidates.Add(Path.Combine(dir, "python.exe"));
            candidates.Add(Path.Combine(dir, "py.exe"));
        }

        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (string candidate in candidates)
        {
            if (string.IsNullOrEmpty(candidate) || !seen.Add(candidate) || !File.Exists(candidate))
            {
                continue;
            }
            if (candidate.IndexOf("WindowsApps", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                continue;
            }
            if (IsValidPython(candidate))
            {
                return candidate;
            }
        }
        return null;
    }

    private static bool IsValidPython(string exe)
    {
        try
        {
            var psi = new ProcessStartInfo
            {
                FileName = exe,
                Arguments = "-B -c \"import sys, tkinter; sys.exit(sys.version_info < (3, 10))\"",
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true
            };
            using (Process p = Process.Start(psi))
            {
                if (p == null)
                {
                    return false;
                }
                if (!p.WaitForExit(5000))
                {
                    try { p.Kill(); } catch { }
                    return false;
                }
                return p.ExitCode == 0;
            }
        }
        catch
        {
            return false;
        }
    }

    private static int Fail(string message, bool checkMode)
    {
        if (checkMode)
        {
            Console.Error.WriteLine(message);
        }
        else
        {
            MessageBox.Show(message, "轻映压缩", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        return 1;
    }
}
