using System;
using System.Diagnostics;
using System.IO;
using System.IO.Pipes;
using System.Text;

// 浩哥剪贴板 轻量启动器：
// 右键菜单直接调用它（几十毫秒），只把命令通过命名管道发给已在运行的实例，
// 不必再启动整个 52MB 的 Python 程序。没有常驻实例时回退为正常启动主程序。
internal static class QuickSend
{
    private const string PipeName = "PasteMate.single.instance.v1";
    private const string MainExe = "浩哥剪贴板.exe";

    private static int Main(string[] args)
    {
        string cmd = args.Length > 0 ? args[0] : "show";
        string arg = args.Length > 1 ? args[1] : "";
        string mainExe = args.Length > 2 ? args[2] : "";
        Log("start cmd=" + cmd + " arg=" + arg + " exe=" + mainExe);

        if (TrySend(cmd + "|" + arg))
        {
            Log("sent ok");
            return 0;
        }

        Log("pipe failed, fallback");
        return LaunchFallback(cmd, arg, mainExe);
    }

    private static void Log(string msg)
    {
        try
        {
            string flag = Environment.GetEnvironmentVariable("PMQUICK_LOG");
            if (string.IsNullOrEmpty(flag))
                return;
            File.AppendAllText(Path.Combine(Path.GetTempPath(), "pmquick.log"),
                DateTime.Now.ToString("HH:mm:ss.fff") + " " + msg + Environment.NewLine);
        }
        catch
        {
        }
    }

    private static bool TrySend(string payload)
    {
        try
        {
            using (var pipe = new NamedPipeClientStream(".", PipeName, PipeDirection.Out))
            {
                pipe.Connect(400);
                byte[] data = Encoding.UTF8.GetBytes(payload);
                pipe.Write(data, 0, data.Length);
                pipe.Flush();
                return true;
            }
        }
        catch
        {
            return false;
        }
    }

    private static int LaunchFallback(string cmd, string arg, string mainExe)
    {
        try
        {
            string exe = mainExe;
            if (string.IsNullOrEmpty(exe) || !File.Exists(exe))
                exe = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, MainExe);
            if (!File.Exists(exe))
                return 1;
            var psi = new ProcessStartInfo(exe);
            switch (cmd)
            {
                case "quick":
                    psi.Arguments = "--quick \"" + arg + "\"";
                    break;
                case "paste":
                    psi.Arguments = "--paste \"" + arg + "\"";
                    break;
                default:
                    psi.Arguments = "";
                    break;
            }
            Process.Start(psi);
            return 0;
        }
        catch
        {
            return 1;
        }
    }
}
