@echo off
setlocal

cd /d "%~dp0"

if not exist "node_modules\pdfjs-dist\cmaps" (
    echo ERROR: node_modules\pdfjs-dist\cmaps was not found.
    echo Run npm install first from the frontend folder.
    exit /b 1
)

if not exist "node_modules\pdfjs-dist\standard_fonts" (
    echo ERROR: node_modules\pdfjs-dist\standard_fonts was not found.
    echo Run npm install first from the frontend folder.
    exit /b 1
)

if not exist "public" mkdir "public"

xcopy /E /I /Y "node_modules\pdfjs-dist\cmaps" "public\cmaps" >nul
if errorlevel 1 (
    echo ERROR: Failed to copy PDF.js CMaps.
    exit /b 1
)

xcopy /E /I /Y "node_modules\pdfjs-dist\standard_fonts" "public\standard_fonts" >nul
if errorlevel 1 (
    echo ERROR: Failed to copy PDF.js standard fonts.
    exit /b 1
)

echo.
echo PDF.js assets installed successfully.
echo   public\cmaps
echo   public\standard_fonts
echo.
echo Restart the Next.js frontend after this command.
endlocal
