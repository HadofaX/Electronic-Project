[CmdletBinding()]
param([string]$Destination)

$ErrorActionPreference = 'Stop'

if (-not $Destination) {
    $desktop = [Environment]::GetFolderPath([Environment+SpecialFolder]::DesktopDirectory)
    if (-not $desktop) { throw 'Windows did not return a desktop folder.' }
    $Destination = Join-Path $desktop 'AirBeat.lnk'
}
$Destination = [IO.Path]::GetFullPath($Destination)
if ([IO.Path]::GetExtension($Destination) -ne '.lnk') {
    throw 'The shortcut destination must have a .lnk extension.'
}

$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$pythonw = Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
$app = Join-Path $PSScriptRoot 'app.py'
$icon = Join-Path $PSScriptRoot 'assets\icon.ico'
foreach ($required in $python, $pythonw, $app, $icon) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw "Missing $required. Run setup_windows.bat from the full AirBeat release."
    }
}

Push-Location -LiteralPath $PSScriptRoot
try {
    $appId = & $python -c 'from app import APP_USER_MODEL_ID; print(APP_USER_MODEL_ID)'
    if ($LASTEXITCODE -ne 0 -or -not $appId) { throw 'Could not read the AirBeat AppUserModelID.' }
} finally {
    Pop-Location
}

# WScript.Shell sets the target and icon. The Shell Link property store sets the taskbar identity.
if (-not ('AirBeatShortcut' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;

public static class AirBeatShortcut
{
    [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
    private class ShellLink { }

    [StructLayout(LayoutKind.Sequential, Pack = 4)]
    private struct PropertyKey
    {
        public Guid Format;
        public uint Id;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct PropVariant
    {
        public ushort Type;
        private ushort reserved1, reserved2, reserved3;
        public IntPtr StringPointer;
        private IntPtr unionPadding;
    }

    [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")]
    [InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IPropertyStore
    {
        void GetCount(out uint count);
        void GetAt(uint index, out PropertyKey key);
        void GetValue(ref PropertyKey key, out PropVariant value);
        void SetValue(ref PropertyKey key, ref PropVariant value);
        void Commit();
    }

    public static void SetAppId(string path, string appId)
    {
        var link = new ShellLink();
        try
        {
            var file = (IPersistFile)link;
            file.Load(path, 2); // STGM_READWRITE
            var properties = (IPropertyStore)link;
            var key = new PropertyKey {
                Format = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"),
                Id = 5 // System.AppUserModel.ID
            };
            var value = new PropVariant {
                Type = 31, // VT_LPWSTR
                StringPointer = Marshal.StringToCoTaskMemUni(appId)
            };
            try
            {
                properties.SetValue(ref key, ref value);
                properties.Commit();
                file.Save(path, true);
            }
            finally
            {
                Marshal.FreeCoTaskMem(value.StringPointer);
            }
        }
        finally
        {
            Marshal.FinalReleaseComObject(link);
        }
    }
}
'@
}

$staged = Join-Path (Split-Path -Parent $Destination) ('.AirBeat-' + [guid]::NewGuid().ToString('N') + '.lnk')
try {
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($staged)
    $shortcut.TargetPath = $pythonw
    $shortcut.Arguments = '"' + $app + '"'
    $shortcut.WorkingDirectory = $PSScriptRoot
    $shortcut.IconLocation = "$icon,0"
    $shortcut.Description = 'AirBeat - Ultrasonic Gesture-Based Musical Instrument'
    $shortcut.Save()
    [AirBeatShortcut]::SetAppId($staged, $appId)
    Move-Item -LiteralPath $staged -Destination $Destination -Force
    Write-Output "AirBeat shortcut created at $Destination"
} finally {
    if (Test-Path -LiteralPath $staged) { Remove-Item -LiteralPath $staged -Force }
}
