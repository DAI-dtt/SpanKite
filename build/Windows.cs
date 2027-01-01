using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;

class SpanKite {
    static string Here = AppDomain.CurrentDomain.BaseDirectory;
    static string Name = "SpanKite";
    [STAThread] static int Main(string[] args) {
        Application.EnableVisualStyles();
        try {
#if INSTALLER
            var self=Application.ExecutablePath;
            string version;
            using(var zip=ZipFile.OpenRead(self))
            using(var text=new StreamReader(zip.GetEntry("app/VERSION").Open())) version=text.ReadToEnd().Trim();
            if(!System.Text.RegularExpressions.Regex.IsMatch(version,@"^\d+\.\d+\.\d+$")) throw new Exception("Invalid version");
            string root=Directory.Exists(@"D:\") ? @"D:\SpanKite\"+Environment.UserName : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),Name);
            if(args.Length==2 && args[0]=="--extract"){
                Unpack(self,args[1]);
                return 0;
            }
            using(var dlg = new FolderBrowserDialog()){
                dlg.Description = "SpanKite "+version+" · 选择安装位置，将创建 SpanKite-"+version+" 子目录。推荐 D 盘短路径，预留 5 GB。";
                dlg.SelectedPath=Directory.Exists(@"D:\") ? @"D:\" : root;
                if(dlg.ShowDialog()!=DialogResult.OK)return 0;
                root=Path.Combine(dlg.SelectedPath,"SpanKite-"+version);
            }
            var f=new Form {Text="SpanKite "+version, Width=435,Height=148,StartPosition=FormStartPosition.CenterScreen,ControlBox=false};
            var bar=new ProgressBar {Left=24,Top=61,Width=368,Height=14,Style=ProgressBarStyle.Marquee};
            f.Controls.Add(bar);
            f.Controls.Add(new Label {Text="正在安装工作站、离线运行环境和教程…",Top=25,Left=24,AutoSize=true});
            Exception problem=null;
            f.Shown+=async (sender,e)=>{try{await Task.Run(()=>Unpack(self,root));}catch(Exception ex){problem=ex;}finally{f.Close();}};
            Application.Run(f);
            if(problem!=null)throw problem;
            string exe=Path.Combine(root,"SpanKite.exe");
            if(MessageBox.Show("安装完成。程序位于 "+exe+"\n创建桌面快捷方式？",Name,MessageBoxButtons.YesNo)==DialogResult.Yes){
                var shortcut=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),"SpanKite "+version+".lnk");
                if(!File.Exists(shortcut)){
                    dynamic sh=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
                    dynamic link=sh.CreateShortcut(shortcut);
                    link.TargetPath=exe;link.WorkingDirectory=root;link.Save();
                }
            }
            Process.Start(exe);
            return 0;
#else
            string rt=Path.Combine(Here,"rt");
            var psi=new ProcessStartInfo(Path.Combine(rt,"pythonw.exe"),"-B -X utf8 \""+Path.Combine(Here,@"app\app.py")+"\"");
            psi.UseShellExecute=false;psi.WorkingDirectory=Here;psi.CreateNoWindow=true;
            var env=psi.EnvironmentVariables;
            foreach(string k in new[]{"PYTHONHOME","PYTHONPATH","VIRTUAL_ENV","QT_PLUGIN_PATH","QT_QPA_PLATFORM_PLUGIN_PATH","QT_QPA_PLATFORM"})env.Remove(k);
            env["PATH"]=rt+";"+Path.Combine(rt,"DLLs")+";"+Environment.SystemDirectory+";"+Environment.GetFolderPath(Environment.SpecialFolder.Windows);
            env["PYTHONNOUSERSITE"]="1";
            env["PYTHONDONTWRITEBYTECODE"]="1";
            env["PYTHONUTF8"]="1";
            string plug=Path.Combine(rt,@"Lib\site-packages\PyQt5\Qt5\plugins");
            env["QT_PLUGIN_PATH"]=plug;env["QT_QPA_PLATFORM_PLUGIN_PATH"]=Path.Combine(plug,"platforms");
            psi.RedirectStandardError=true;
            using(var child=Process.Start(psi)){
                string err=child.StandardError.ReadToEnd();child.WaitForExit();
                if(child.ExitCode!=0)throw new Exception(err.Length>1600 ? err.Substring(err.Length-1600):err);
            }
            return 0;
#endif
        }catch(Exception ex){
            if(args.Length==0)MessageBox.Show(ex.Message,Name,MessageBoxButtons.OK,MessageBoxIcon.Warning);
            return 1;
        }
    }
#if INSTALLER
    static void Unpack(string self,string path){
        path=Path.GetFullPath(path);
        if(path.Length>58 || Directory.Exists(path) || File.Exists(path))throw new IOException("请选更短的路径，且不要覆盖已有安装。");
        if(new DriveInfo(Path.GetPathRoot(path)).AvailableFreeSpace<5000000000L)throw new IOException("至少需要 5 GB 空间。");
        var stage=path+".tmp-"+Guid.NewGuid().ToString("N").Substring(0,8);
        Directory.CreateDirectory(stage);
        using(var zip=ZipFile.OpenRead(self)){
            foreach(var item in zip.Entries){
                var dest=Path.GetFullPath(Path.Combine(stage,item.FullName));
                if(!dest.StartsWith(stage+"\\",StringComparison.OrdinalIgnoreCase) || item.FullName.Contains(":") || item.Name=="")throw new IOException("Invalid entry");
                Directory.CreateDirectory(Path.GetDirectoryName(dest));
                item.ExtractToFile(dest,false);
                if(new FileInfo(dest).Length!=item.Length)throw new IOException("Incomplete installation");
            }
        }
        Directory.Move(stage,path);
    }
#endif
}
