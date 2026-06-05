@echo off
setlocal enabledelayedexpansion
title Aseprite Builder Pro - [Full Pipeline]

:: =================================================================
:: 1. CONFIGURATION
:: =================================================================
:: This sets the workspace to the folder where the .bat file is located
set "ROOT_DIR=%~dp0workspace"
set "ASEPRITE_DIR=%ROOT_DIR%\aseprite"
set "BUILD_DIR=%ROOT_DIR%\build"
set "SKIA_DIR=%ROOT_DIR%\skia"
set "INSTALLER_DIR=%ROOT_DIR%\installer"
set "SKIA_ZIP=%ROOT_DIR%\Skia-Windows-Release-x64.zip"
set "ISS_FILE=%ROOT_DIR%\aseprite_installer.iss"

:: =================================================================
:: 2. PRE-FLIGHT CHECKS
:: =================================================================
echo [1/6] Running Safety Checks...
if not exist "%ROOT_DIR%" mkdir "%ROOT_DIR%"
if not exist "%ROOT_DIR%" (
    echo [!] Failed to create workspace directory: %ROOT_DIR%
    pause & exit /b 1
)

:: Check for required tools in PATH
where cmake >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo [!] CMake is not installed or not in PATH.
    echo     Install from: https://cmake.org/download/
    pause & exit /b 1
)

where ninja >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo [!] Ninja is not installed or not in PATH.
    echo     Install from: https://ninja-build.org/
    pause & exit /b 1
)

:: Locate Visual Studio
set "VS_INSTALL_DIR="
for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.Component.MSBuild -property installationPath`) do set "VS_INSTALL_DIR=%%i"
if not defined VS_INSTALL_DIR (
    echo [!] Visual Studio 2022/2019 with MSBuild not found.
    echo     Install Visual Studio with C++ build tools.
    pause & exit /b 1
)
echo [+] Found Visual Studio at: %VS_INSTALL_DIR%

:: =================================================================
:: 3. FETCH VERSION & DYNAMIC DOWNLOAD URL
:: =================================================================
echo [2/6] Fetching latest release metadata...
:: This PowerShell block finds the EXACT 'Source.zip' asset URL to avoid 404 errors
set "PS_CMD=$ErrorActionPreference='Stop'; $r=(Invoke-WebRequest -UseBasicParsing https://api.github.com/repos/aseprite/aseprite/releases/latest).Content|ConvertFrom-Json; $u=$r.assets|Where-Object {$_.name -like '*Source.zip'}|Select-Object -ExpandProperty browser_download_url; $v=$r.tag_name; if(-not $u){throw 'No Source.zip asset found'}; if(-not $v){throw 'No tag_name found'}; echo \"$u|$v\""

for /f "tokens=1,2 delims=|" %%a in ('powershell -Command "%PS_CMD%"') do (
    set "DOWNLOAD_URL=%%a"
    set "ASE_VER=%%b"
)

if "%DOWNLOAD_URL%"=="" (
    echo [!] Critical Error: Could not find the Source.zip download link.
    echo     The GitHub API may be rate-limited or the release format changed.
    pause & exit /b 1
)
if "%ASE_VER%"=="" (
    echo [!] Critical Error: Could not determine the Aseprite version.
    pause & exit /b 1
)
echo [+] Detected Version: %ASE_VER%
echo [+] Asset URL: %DOWNLOAD_URL%

echo.
echo WARNING: This will wipe %ROOT_DIR% for a clean build.
set /p "CONFIRM=Proceed with build? (Y/N): "
if /i "%CONFIRM%" neq "Y" exit /b 0

:: =================================================================
:: 4. CLEANING & DOWNLOADING
:: =================================================================
echo [3/6] Cleaning and Downloading...
rd /s /q "%ASEPRITE_DIR%" 2>nul
rd /s /q "%BUILD_DIR%" 2>nul
mkdir "%BUILD_DIR%" 2>nul
mkdir "%INSTALLER_DIR%" 2>nul
mkdir "%ASEPRITE_DIR%" 2>nul

:: Download Aseprite Source
set "ASE_ZIP=%ROOT_DIR%\aseprite_src.zip"
echo Downloading Aseprite...
powershell -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%DOWNLOAD_URL%' -OutFile '%ASE_ZIP%'"
if %ERRORLEVEL% neq 0 (
    echo [!] Failed to download Aseprite source.
    pause & exit /b 1
)
if not exist "%ASE_ZIP%" (
    echo [!] Download completed but source zip not found at: %ASE_ZIP%
    pause & exit /b 1
)

:: Smart Extraction
echo Extracting Aseprite...
set "TEMP_EXTRACT=%ROOT_DIR%\temp_ext"
mkdir "%TEMP_EXTRACT%" 2>nul
powershell -Command "$ErrorActionPreference='Stop'; Expand-Archive -Force '%ASE_ZIP%' '%TEMP_EXTRACT%'"
if %ERRORLEVEL% neq 0 (
    echo [!] Failed to extract Aseprite source archive.
    pause & exit /b 1
)
for /d %%f in ("%TEMP_EXTRACT%\*") do xcopy /e /y /q "%%f\*" "%ASEPRITE_DIR%\"
rd /s /q "%TEMP_EXTRACT%"
del /f /q "%ASE_ZIP%"

if not exist "%ASEPRITE_DIR%\CMakeLists.txt" (
    echo [!] Extraction failed: CMakeLists.txt not found in %ASEPRITE_DIR%
    pause & exit /b 1
)

:: Download Skia (If not present)
if not exist "%SKIA_ZIP%" (
    echo Downloading Skia...
    powershell -Command "$ErrorActionPreference='Stop'; Invoke-WebRequest -Uri 'https://github.com/aseprite/skia/releases/latest/download/Skia-Windows-Release-x64.zip' -OutFile '%SKIA_ZIP%'"
    if !ERRORLEVEL! neq 0 (
        echo [!] Failed to download Skia.
        pause & exit /b 1
    )
)
if not exist "%SKIA_ZIP%" (
    echo [!] Skia archive not found at: %SKIA_ZIP%
    pause & exit /b 1
)

:: Extract Skia
echo Extracting Skia...
if exist "%SKIA_DIR%" rd /s /q "%SKIA_DIR%"
mkdir "%SKIA_DIR%" 2>nul
powershell -Command "$ErrorActionPreference='Stop'; Expand-Archive -Force '%SKIA_ZIP%' '%SKIA_DIR%'"
if %ERRORLEVEL% neq 0 (
    echo [!] Failed to extract Skia archive.
    pause & exit /b 1
)

:: =================================================================
:: 5. BUILD
:: =================================================================
echo [4/6] Configuring and Building...

:: Initialize MSVC environment
call "%VS_INSTALL_DIR%\Common7\Tools\VsDevCmd.bat" -arch=x64
if %ERRORLEVEL% neq 0 (
    echo [!] Failed to initialize Visual Studio environment.
    pause & exit /b 1
)

:: Run CMake
cd /d "%BUILD_DIR%"
cmake -G Ninja ^
    -DCMAKE_BUILD_TYPE=RelWithDebInfo ^
    -DLAF_BACKEND=skia ^
    -DSKIA_DIR="%SKIA_DIR%" ^
    -DSKIA_LIBRARY_DIR="%SKIA_DIR%\out\Release-x64" ^
    -DSKIA_LIBRARY="%SKIA_DIR%\out\Release-x64\skia.lib" ^
    -DENABLE_UPDATER=OFF ^
    "%ASEPRITE_DIR%"
if %ERRORLEVEL% neq 0 (
    echo [!] CMake configuration failed.
    pause & exit /b 1
)

:: Compile
echo [5/6] Compiling...
ninja
if %ERRORLEVEL% neq 0 (
    echo [!] Ninja build failed.
    pause & exit /b 1
)

if not exist "%BUILD_DIR%\bin\aseprite.exe" (
    echo [!] Build completed but aseprite.exe not found.
    pause & exit /b 1
)
echo [+] Build successful!

:: =================================================================
:: 6. PACKAGE INSTALLER
:: =================================================================
echo [6/6] Creating Installer...

:: Copy OpenSSL DLLs if available
set "SSL_DIR=C:\Program Files\OpenSSL\bin"
if exist "%SSL_DIR%\libcrypto-3-x64.dll" (
    copy /y "%SSL_DIR%\libcrypto-3-x64.dll" "%BUILD_DIR%\bin\"
    copy /y "%SSL_DIR%\libssl-3-x64.dll" "%BUILD_DIR%\bin\"
    echo [+] OpenSSL DLLs copied.
) else (
    echo [!] WARNING: OpenSSL DLLs not found at %SSL_DIR%. App may not run without them.
)

:: Check for Inno Setup
set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
    echo [!] Inno Setup 6 not found. Cannot create installer.
    echo     Download from: https://jrsoftware.org/isdl.php
    echo     The built binary is available at: %BUILD_DIR%\bin\aseprite.exe
    pause & exit /b 1
)

:: Generate ISS script
(
echo [Setup]
echo AppName=Aseprite
echo AppVersion=%ASE_VER%
echo DefaultDirName={autopf}\Aseprite
echo DefaultGroupName=Aseprite
echo OutputBaseFilename=aseprite-setup
echo OutputDir=%INSTALLER_DIR%
echo Compression=lzma
echo SolidCompression=yes
echo [Files]
echo Source: "%BUILD_DIR%\bin\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
echo [Icons]
echo Name: "{group}\Aseprite"; Filename: "{app}\aseprite.exe"
) > "%ISS_FILE%"

"%ISCC%" "%ISS_FILE%"
if %ERRORLEVEL% neq 0 (
    echo [!] Inno Setup packaging failed.
    pause & exit /b 1
)

if not exist "%INSTALLER_DIR%\aseprite-setup.exe" (
    echo [!] Installer was not created.
    pause & exit /b 1
)

echo.
echo ===================================================================
echo  BUILD COMPLETE!
echo  Installer: %INSTALLER_DIR%\aseprite-setup.exe
echo  Version:   %ASE_VER%
echo ===================================================================
pause
