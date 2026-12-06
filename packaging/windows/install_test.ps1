<#
Installs the test-identity MSIX on this Windows and runs it as a player would (WL-115).

For a throwaway machine only: .github/workflows/store.yml runs it on a GitHub-hosted runner, which is admin and
discarded after the job, and it refuses to install anywhere else. It trusts a throwaway certificate machine-wide and
installs the package. The certificate's private key is made non-exportable in this machine's certificate store, so
there is no .pfx to leak.

Windows PowerShell 5.1 on purpose: PowerShell 7 reaches the Appx module only through a compatibility session.
Dot-sourced (`. .\install_test.ps1`), it only defines its functions and installs nothing, so the terminal and
window checks can be tried on an unpacked build: Test-Window (Start-Process <dir>\wholagged.exe -PassThru).
#>
param([string]$Package)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 3.0
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)  # the log shows the app's non-ASCII text as it is

# make_msix.py's test identity, the manifest's names and the number of checks (tests/test_msix.py keeps them equal).
$Publisher = 'CN=wholagged-local-test'
$IdentityName = 'wholagged.LocalTest'
$AppId = 'wholagged'
$AppName = 'wholagged'
$CliCommand = 'wholagged-cli'
$CheckCount = 7
# cli.lang_invalid in any of the three languages: it is shown in the computer's language, which is the runner's.
$WrongLanguage = '^--lang: .*\bxx\b'

Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;

namespace WholaggedInstallTest {
    [ComImport, Guid("2e941141-7f97-4756-ba1d-9decde894a3d"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IApplicationActivationManager {
        // Only the first method is called; the HRESULT becomes an exception.
        void ActivateApplication([MarshalAs(UnmanagedType.LPWStr)] string appUserModelId,
                                 [MarshalAs(UnmanagedType.LPWStr)] string arguments, int options, out uint processId);
    }

    [ComImport, Guid("45BA127D-10A8-46EA-8AB7-56EA9078943C")]
    class ApplicationActivationManager {}

    public static class StartMenu {
        const int NoErrorUi = 2;  // AO_NOERRORUI: a failure is an exception here, never a dialog on the runner

        // What the Start menu entry does: start the package's app by its AppUserModelID. Returns the process id.
        public static uint Start(string appUserModelId, string arguments) {
            var manager = (IApplicationActivationManager)new ApplicationActivationManager();
            uint processId;
            manager.ActivateApplication(appUserModelId, arguments, NoErrorUi, out processId);
            return processId;
        }
    }
}
'@

function Get-SdkTool([string]$Name) {
    # The newest installed Windows SDK's x64 copy of a tool, as make_msix.py finds makeappx.
    $bin = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10\bin'
    $tool = Get-ChildItem $bin -Directory | Where-Object Name -Match '^10(\.\d+){3}$' |
        Sort-Object { [version]$_.Name } -Descending |
        ForEach-Object { Join-Path $_.FullName "x64\$Name.exe" } | Where-Object { Test-Path $_ } |
        Select-Object -First 1
    if (-not $tool) { throw "$Name.exe not found under ${bin}: install the Windows SDK" }
    $tool
}

function Install-TestPackage([string]$Path) {
    # A code-signing certificate for the test publisher, valid for a day; its key never leaves this store.
    $cert = New-SelfSignedCertificate -Type Custom -Subject $Publisher -KeyUsage DigitalSignature `
        -KeyExportPolicy NonExportable -FriendlyName "$AppName install test (throwaway)" -CertStoreLocation Cert:\CurrentUser\My `
        -NotAfter (Get-Date).AddDays(1) -TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.3', '2.5.29.19={text}')
    # To the log, not into this function's output: that is the installed package, and only it.
    & (Get-SdkTool signtool) sign /fd SHA256 /sha1 $cert.Thumbprint /s My $Path | Out-Host
    if ($LASTEXITCODE) { throw "signtool failed with exit code $LASTEXITCODE" }
    # Only machine-wide trust lets Add-AppxPackage install it (0x800B0109 otherwise); the public part is enough.
    $store = [Security.Cryptography.X509Certificates.X509Store]::new('TrustedPeople', 'LocalMachine')
    $store.Open('ReadWrite')
    try { $store.Add([Security.Cryptography.X509Certificates.X509Certificate2]::new($cert.RawData)) }
    finally { $store.Close() }
    Add-AppxPackage -Path $Path
    $installed = Get-AppxPackage -Name $IdentityName
    if (-not $installed) { throw "$IdentityName is not installed after Add-AppxPackage" }
    Write-Host "installed $($installed.PackageFullName)"
    $installed
}

function New-CleanStart([string]$File, [string]$Arguments, [string]$ProgramFolder) {
    # Only what Windows itself needs: PATH holds Windows' own folders and $ProgramFolder, no Python, no uv. It
    # starts in a new empty folder (the caller removes it) and doesn't search its current folder for programs, so
    # no file there can stand in for one.
    $start = [Diagnostics.ProcessStartInfo]::new($File, $Arguments)
    $start.WorkingDirectory = (New-Item -ItemType Directory (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid()))).FullName
    $start.UseShellExecute = $false
    $start.EnvironmentVariables.Clear()
    foreach ($name in 'SystemRoot', 'SystemDrive', 'windir', 'TEMP', 'TMP', 'USERPROFILE', 'APPDATA',
            'LOCALAPPDATA', 'ProgramData', 'USERNAME', 'COMPUTERNAME') {
        $start.EnvironmentVariables[$name] = [Environment]::GetEnvironmentVariable($name)
    }
    $start.EnvironmentVariables['PATH'] = "$env:SystemRoot\System32;$env:SystemRoot;$ProgramFolder"
    $start.EnvironmentVariables['NoDefaultCurrentDirectoryInExePath'] = '1'
    $start
}

function Stop-Tree([Diagnostics.Process]$Process) {
    # The process and what it started: killing only cmd.exe would leave the program holding the step's output.
    & "$env:SystemRoot\System32\taskkill.exe" /T /F /PID $Process.Id | Out-Host
}

function Invoke-Terminal([string]$CommandLine, [string]$ProgramFolder) {
    # cmd.exe runs the command as a player's terminal would. Its output is read from cmd's handles, so it only
    # arrives here if the program printed into the terminal that started it, not into a console window of its own.
    $start = New-CleanStart "$env:SystemRoot\System32\cmd.exe" "/d /c $CommandLine" $ProgramFolder
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $start.StandardOutputEncoding = [Text.UTF8Encoding]::new($false)  # Python's UTF-8 mode
    $start.StandardErrorEncoding = [Text.UTF8Encoding]::new($false)
    try {
        $process = [Diagnostics.Process]::Start($start)
        $out = $process.StandardOutput.ReadToEndAsync()
        $err = $process.StandardError.ReadToEndAsync()
        if (-not $process.WaitForExit(120000)) { Stop-Tree $process; throw "$CommandLine still runs after 120 s" }
        $process.WaitForExit()  # and the output read to its end
        [pscustomobject]@{ ExitCode = $process.ExitCode; Out = $out.Result; Err = $err.Result }
    }
    finally { Remove-Item -LiteralPath $start.WorkingDirectory -Recurse -Force -ErrorAction SilentlyContinue }
}

function Test-Cli([string]$ProgramFolder) {
    $run = Invoke-Terminal "$CliCommand --lang en" $ProgramFolder
    Write-Host $run.Out
    if ($run.ExitCode -ne 0) { throw "$CliCommand --lang en exited with $($run.ExitCode): $($run.Err)" }
    $lines = $run.Out -split "`r?`n"
    if ($lines[0] -notmatch "^$AppName \S+ ") { throw "no '$AppName <version>' header: $($lines[0])" }
    $results = @($lines | Where-Object { $_ -match '^\[(OK| ! |XX| - )\] ' }).Count
    if ($results -ne $CheckCount) { throw "$results check results printed, not $CheckCount" }
    foreach ($label in 'VERDICT: ', 'Whose side: ') {
        if (-not ($lines | Where-Object { $_.StartsWith($label) })) { throw "no '$label' line" }
    }
    # A usage error's exit code comes through the alias and cmd as well.
    $wrong = Invoke-Terminal "$CliCommand --lang xx" $ProgramFolder
    if ($wrong.ExitCode -ne 2) { throw "$CliCommand --lang xx exited with $($wrong.ExitCode), not 2" }
    if ($wrong.Err -notmatch $WrongLanguage) { throw "$CliCommand --lang xx printed no error: $($wrong.Err)" }
    Write-Host "$CliCommand prints its checks and verdict in the calling terminal, exit codes 0 and 2"
}

function Start-FromStartMenu([string]$AppUserModelId, [string]$Arguments = '') {
    $process = Get-Process -Id ([WholaggedInstallTest.StartMenu]::Start($AppUserModelId, $Arguments))
    $null = $process.Handle  # held from now on, so its exit code can still be read once it ends
    $process
}

function Wait-Element($Parent, [string]$Scope, $Condition, [string]$What, [int]$Seconds = 30) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    do {
        $element = $Parent.FindFirst($Scope, $Condition)
        if ($element) { return $element }
        Start-Sleep -Milliseconds 250
    } while ((Get-Date) -lt $deadline)
    throw "no $What within $Seconds s"
}

function Wait-Window([Diagnostics.Process]$Process) {
    $auto = [Windows.Automation.AutomationElement]
    $condition = [Windows.Automation.AndCondition]::new(
        [Windows.Automation.PropertyCondition]::new($auto::ProcessIdProperty, $Process.Id),
        [Windows.Automation.PropertyCondition]::new($auto::ControlTypeProperty, [Windows.Automation.ControlType]::Window))
    $window = Wait-Element $auto::RootElement 'Children' $condition "window from process $($Process.Id)"
    if ($window.Current.Name -ne $AppName) { throw "the window is called '$($window.Current.Name)', not $AppName" }
    $window
}

function Wait-Exit([Diagnostics.Process]$Process, [int]$Expected) {
    if (-not $Process.WaitForExit(30000)) { Stop-Tree $Process; throw "process $($Process.Id) still runs after 30 s" }
    if ($Process.ExitCode -ne $Expected) { throw "process $($Process.Id) exited with $($Process.ExitCode), not $Expected" }
}

function Test-Window([Diagnostics.Process]$Process, [string]$How = 'from the Start menu') {
    $window = Wait-Window $Process
    $window.GetCurrentPattern([Windows.Automation.WindowPattern]::Pattern).Close()
    Wait-Exit $Process 0
    Write-Host "$AppName.exe $How showed its window and closed with exit code 0"
}

function Test-MessageBox([Diagnostics.Process]$Process) {
    # `--lang xx` in a program without a console: the message goes into a box (__init__.usage_error).
    $box = Wait-Window $Process
    # The OK button first: once UI Automation shows it, the box's label is there to read too.
    $ok = Wait-Element $box 'Descendants' ([Windows.Automation.AndCondition]::new(
        [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ControlTypeProperty,
            [Windows.Automation.ControlType]::Button),
        [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty, 'OK'))) 'OK button'
    $texts = $box.FindAll('Descendants', [Windows.Automation.Condition]::TrueCondition) | ForEach-Object { $_.Current.Name }
    if (-not ($texts | Where-Object { $_ -match $WrongLanguage })) { throw "the box doesn't name the wrong language: $texts" }
    $ok.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
    Wait-Exit $Process 2
    Write-Host "$AppName.exe --lang xx showed the message box and exited with 2 after OK"
}

if ($MyInvocation.InvocationName -ne '.') {
    # The signing key and the machine-wide trust stay behind for a day: only a machine thrown away after the job.
    if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {
        throw 'only on a GitHub-hosted runner: it trusts a certificate machine-wide and installs the package'
    }
    if (-not $Package) { throw 'give -Package <the test-identity .msix from make_msix.py>' }
    $installed = Install-TestPackage (Resolve-Path $Package).Path
    Test-Cli "$env:LOCALAPPDATA\Microsoft\WindowsApps"  # where Windows puts the app execution alias
    $aumid = "$($installed.PackageFamilyName)!$AppId"
    Test-Window (Start-FromStartMenu $aumid)
    Test-MessageBox (Start-FromStartMenu $aumid '--lang xx')
    # The Start menu starts the window in the user's own environment. The installed program started directly with
    # no Python or uv on PATH shows that Qt, which the terminal program never loads, needs nothing from it either.
    $start = New-CleanStart (Join-Path $installed.InstallLocation "$AppName.exe") '' ''
    try { Test-Window ([Diagnostics.Process]::Start($start)) 'with no Python or uv on PATH' }
    finally { Remove-Item -LiteralPath $start.WorkingDirectory -Recurse -Force -ErrorAction SilentlyContinue }
    Write-Host 'install test passed'
}
