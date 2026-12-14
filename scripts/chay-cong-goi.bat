@echo off
setlocal
rem Tep goi mong cho D:\he-thong-phap-ly-bds\chay-cong.bat (mau trong scripts\chay-cong-goi.bat).
rem Ban chinh nam trong ma nguon: ma-nguon\scripts\chay-cong.bat.
rem Dat GOC_DU_AN bang thu muc goc du an roi goi ban chinh va tra dung ma thoat.
rem Neu may moi chua co ma-nguon\scripts\chay-cong.bat (chua co kho Git): lay ma tu bundle mot lan roi goi ban chinh.
set "GOC_DU_AN=%~dp0"
if exist "%GOC_DU_AN%ma-nguon\scripts\chay-cong.bat" goto goi_chinh

rem --- May moi: chua co ma-nguon\scripts\chay-cong.bat -> lay ma tu bundle mot lan ---
chcp 65001 >nul
set "CHE_DO="
for %%T in (%2 %3 %4) do if /i "%%~T"=="tu-dong" set "CHE_DO=tu-dong"
if not exist "%GOC_DU_AN%ma-nguon" mkdir "%GOC_DU_AN%ma-nguon"
pushd "%GOC_DU_AN%ma-nguon"
if errorlevel 1 goto loi_thumuc

where git >nul 2>&1
if not errorlevel 1 goto co_git
if exist "C:\Program Files\Git\cmd\git.exe" goto them_path
echo May chua co Git. Dang cai Git bang winget (bam Yes/Dong y neu Windows hoi)...
winget install --id Git.Git -e --silent --accept-package-agreements --accept-source-agreements
:them_path
set "PATH=C:\Program Files\Git\cmd;%PATH%"
where git >nul 2>&1
if errorlevel 1 goto loi_git
:co_git
set "GIT_CONFIG_COUNT=1"
set "GIT_CONFIG_KEY_0=safe.directory"
set "GIT_CONFIG_VALUE_0=*"
set "KHO_MOI="
if not exist ".git" set "KHO_MOI=1"
if not defined KHO_MOI git rev-parse -q --verify HEAD >nul 2>&1
if not defined KHO_MOI if errorlevel 1 set "KHO_MOI=1"
if not defined KHO_MOI goto loi_thieu_chinh
if not exist "%GOC_DU_AN%00-ban-giao\ma-nguon-git.bundle" goto loi_bundle
if not exist ".git" git init -q -b main
git config core.autocrlf false
git config core.eol lf
git fetch -q "%GOC_DU_AN%00-ban-giao\ma-nguon-git.bundle" main "+refs/tags/*:refs/tags/*"
if errorlevel 1 goto loi_bundle
git reset -q --hard FETCH_HEAD
if errorlevel 1 goto loi_bundle
echo Da lay ma-nguon tu bundle (may chua co kho Git).
popd
if not exist "%GOC_DU_AN%ma-nguon\scripts\chay-cong.bat" goto loi_thieu_chinh_ngoai

:goi_chinh
call "%GOC_DU_AN%ma-nguon\scripts\chay-cong.bat" %*
exit /b %errorlevel%

:loi_thumuc
echo [LOI] Khong vao duoc thu muc ma-nguon.
goto loi_het
:loi_git
popd
echo [LOI] Cai Git that bai. Cai tay tu git-scm.com roi chay lai.
goto loi_het
:loi_bundle
popd
echo [LOI] ma-nguon chua co kho Git va khong doc duoc tep %GOC_DU_AN%00-ban-giao\ma-nguon-git.bundle de lay ma.
goto loi_het
:loi_thieu_chinh
popd
:loi_thieu_chinh_ngoai
echo [LOI] Khong thay ban chinh %GOC_DU_AN%ma-nguon\scripts\chay-cong.bat.
goto loi_het
:loi_het
echo.
if /i not "%CHE_DO%"=="tu-dong" pause
exit /b 2
