[Setup]
AppId=ProcessProxyPicker.Win64
AppName=进程代理切换器
AppVersion=1.0.1
DefaultDirName={autopf}\ProcessProxyPicker
DisableDirPage=yes
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
MinVersion=10.0.17763
PrivilegesRequired=admin
SetupIconFile=flow.ico
UninstallDisplayIcon={app}\进程代理切换器.exe
OutputDir=dist
OutputBaseFilename=进程代理切换器-1.0.1-x64-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
RestartApplications=no
AppMutex=Local\ProcessProxyPickerUI
[Languages]
Name: "zh"; MessagesFile: "zh.isl"
[Files]
Source: "payload\进程代理切换器\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{commondesktop}\进程代理切换器"; Filename: "{app}\进程代理切换器.exe"; WorkingDir: "{app}"
Name: "{commonprograms}\进程代理切换器"; Filename: "{app}\进程代理切换器.exe"; WorkingDir: "{app}"
[Run]
Filename: "{app}\进程代理切换器.exe"; Description: "启动进程代理切换器"; Flags: postinstall nowait skipifsilent runascurrentuser
[Messages]
ReadyLabel1=准备安装 [name]。缺少依赖时将联网下载并校验 .NET Framework 或 ProxiFyre 官方安装程序。后者会按需安装 VC++ 运行库、Windows Packet Filter 网络驱动和系统服务，期间网络可能短暂中断。请自行提供本地 SOCKS5 代理。
[Code]
function FrameworkReady():Boolean;
var V:Cardinal;
begin
 Result:=RegQueryDWordValue(HKLM64,'SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full','Release',V) and (V>=461808);
end;
function BackendReady():Boolean;
var A,B,C,D:Word; V:Cardinal;
begin
 Result:=RegKeyExists(HKLM64,'SYSTEM\CurrentControlSet\Services\ProxiFyreService') and
 RegKeyExists(HKLM64,'SYSTEM\CurrentControlSet\Services\NDISRD') and
 FileExists(ExpandConstant('{sys}\drivers\ndisrd.sys')) and
 RegQueryDWordValue(HKLM64,'SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64','Installed',V) and (V=1) and
 GetVersionComponents(ExpandConstant('{sys}\vcruntime140.dll'),A,B,C,D) and ((A>14) or ((A=14) and ((B>44) or ((B=44) and (C>=35211))))) and
 GetVersionComponents(ExpandConstant('{autopf}\ProxiFyre\ProxiFyre.exe'),A,B,C,D) and ((A>2) or ((A=2) and (B>=9)));
end;
function FetchInstall(URL,FileName,Hash,Args:String;var NeedsRestart:Boolean):String;
var RC:Integer;
begin
 Result:='';
 try
   WizardForm.StatusLabel.Caption:='正在下载并验证 '+FileName;
   DownloadTemporaryFile(URL,FileName,Hash,nil);
   if not Exec(ExpandConstant('{tmp}\')+FileName,Args,'',SW_SHOW,ewWaitUntilTerminated,RC) then Result:='无法启动 '+FileName
   else if (RC=3010) or (RC=1641) then begin NeedsRestart:=True;Result:='请重启后再次运行安装包。';end
   else if RC<>0 then Result:=FileName+' 安装失败，错误码 '+IntToStr(RC);
 except
   Result:='请检查网络连接后重试。'+GetExceptionMessage;
 end;
end;
function PrepareToInstall(var NeedsRestart:Boolean):String;
begin
 Result:='';
 if not FrameworkReady then begin
  Result:=FetchInstall('https://go.microsoft.com/fwlink/?linkid=2088631','net48.exe','0A3A390C47E639D0F7FC65B21195FEE6B7F65B066F80F70C60FAB191D14B7E40','/passive /norestart',NeedsRestart);
  if Result<>'' then exit;
  if not FrameworkReady then begin Result:='.NET Framework 未就绪，请修复后重试。';exit;end;
 end;
 Log('Framework ready');
 if not BackendReady then begin
  Result:=FetchInstall('https://github.com/wiresock/proxifyre/releases/download/v2.9.0/ProxiFyre-2.9.0-win-x64-setup.exe','ProxiFyre-2.9.0-win-x64-setup.exe','02c1d9c215d06be0a78e7fba874e6c9f48ccc785c1f1920c606fc6e60924bd44','/install /passive /norestart',NeedsRestart);
  if Result<>'' then exit;
  if not BackendReady then begin Result:='ProxiFyre 服务或驱动未就绪，请修复后重新运行。';exit;end;
 end else Log('Reusing existing ProxiFyre service and driver');
end;
