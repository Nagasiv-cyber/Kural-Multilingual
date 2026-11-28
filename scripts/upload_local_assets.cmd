@echo off
setlocal
REM Run this from the extracted KURAL Multilingual upload package folder on Windows.
where git >nul 2>&1
if errorlevel 1 (
  echo ERROR: Git is not installed or is not on PATH.
  pause
  exit /b 1
)
if not exist "phrase_model_v23.joblib" (
  echo ERROR: phrase_model_v23.joblib not found next to this script.
  echo Generate it first with: py train_v23.py
  pause
  exit /b 1
)
if exist "Kural-Multilingual_Git\.git" (
  echo Existing Kural-Multilingual checkout found; pulling latest changes...
  git -C Kural-Multilingual_Git pull --ff-only || goto :fail
) else (
  git clone https://github.com/Nagasiv-cyber/Kural-Multilingual.git Kural-Multilingual_Git || goto :fail
)
copy /Y "phrase_model_v23.joblib" "Kural-Multilingual_Git\phrase_model_v23.joblib" >nul || goto :fail
cd Kural-Multilingual_Git || goto :fail
git add phrase_model_v23.joblib
git diff --cached --quiet
if not errorlevel 1 (
  echo No new model file to push.
  goto :done
)
git commit -m "Add locally trained KURAL gesture model" || goto :fail
git push origin main || goto :fail
:done
echo.
echo Upload complete. Visit https://github.com/Nagasiv-cyber/Kural-Multilingual
pause
exit /b 0
:fail
echo.
echo An error occurred. Check GitHub sign-in and terminal output.
pause
exit /b 1
