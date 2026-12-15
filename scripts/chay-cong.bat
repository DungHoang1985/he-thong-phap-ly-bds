@echo off
rem Chay cong: chay-cong.bat <dot> [tu-dong] [gd] [nhanh]
rem   <dot>   : ten dot, vi du t4b -> ket qua o ket-qua-<dot>\bao-cao-may-anh\
rem   tu-dong : khong dung "pause", khong mo Notepad (de Claude Code chay)
rem   gd      : giai doan 1, 2a hoac 2b (mac dinh 2a)
rem   nhanh   : cong nhanh (dung 1 lan, kiem thu khong mo trinh duyet, tieu chi tinh) - chi de kiem sau moi lan sua,
rem             KHONG dung de chot dot, nhap thu vien hay dong giai doan
rem   Cac tham so sau <dot> dat theo thu tu nao cung duoc.
rem Ma thoat: ma thoat cua scripts\kiem_cong.py (0 = phan may dat; cong nhanh: moi tieu chi da chay dat);
rem   2 = dung truoc khi chay cong; 3 = phan may dat nhung tao hoac kiem bundle sao luu hong;
rem   4 = may ban qua tran thoi gian cho, chua chay cong (scripts\cho_may_ranh.py, 09/12/2026).
rem K1 (12/11/2026, loi S9): khong ghi cau hinh Git toan may (safe.directory qua bien GIT_CONFIG_*); tra ma thoat.
rem K2 (12/11/2026, cong hai tang - QUY-TAC muc 4, E-K2-02 va E-K2-04):
rem   - cong chay thang tren cay lam viec ma-nguon; KHONG dat lai cay theo bundle nua.
rem     Cong day du: con thay doi chua luu Git thi DUNG - ket qua phai gan voi dung mot lan luu Git.
rem     Cong nhanh: chay duoc khi con thay doi chua luu (bao cao ghi ro).
rem   - ma-nguon chua co kho Git (may moi): lay ma tu bundle mot lan.
rem   - cong day du dat phan may: tao lai bundle sao luu, kiem bang kiem_bundle.py.
rem   - TINH-TRANG.md sinh lai sau moi luot cong.
rem   - chi tai trinh duyet Chromium (can mang) khi may chua co.
rem   Bien CHAY_CONG_CHI_KIEM_GIT=1: chi lam buoc Git roi dung (de kiem thu tep nay).
rem Ban chinh trong ma nguon (scripts\chay-cong.bat); goc du an lay tu bien GOC_DU_AN hoac thu muc cha cua ma-nguon.
chcp 65001 >nul
set "MA_THOAT=2"
if not defined GOC_DU_AN for %%I in ("%~dp0..\..") do set "GOC_DU_AN=%%~fI"
if not "%GOC_DU_AN:~-1%"=="\" set "GOC_DU_AN=%GOC_DU_AN%\"
if not exist "%GOC_DU_AN%tam-cong" mkdir "%GOC_DU_AN%tam-cong"
set "TEMP=%GOC_DU_AN%tam-cong"
set "TMP=%GOC_DU_AN%tam-cong"
set "DOT=%~1"
set "CHE_DO="
set "NHANH="
set "GD=2a"
for %%T in (%2 %3 %4) do (
  if /i "%%~T"=="tu-dong" (set "CHE_DO=tu-dong") else if /i "%%~T"=="nhanh" (set "NHANH=1") else set "GD=%%~T"
)
if "%DOT%"=="" goto loi_thamso
if not "%GD%"=="1" if not "%GD%"=="2a" if not "%GD%"=="2b" goto loi_gd
set PYTHONIOENCODING=utf-8
cd /d "%GOC_DU_AN%ma-nguon"
if errorlevel 1 goto loi_thumuc
echo ============================================================
if defined NHANH echo   CONG NHANH GD%GD% - chi de kiem sau moi lan sua, cho khoang 10 phut
if not defined NHANH echo   CHAY CONG DAY DU GD%GD% - cho khoang 30 phut
echo   KHONG TAT cua so den nay. (dot %DOT%)
echo ============================================================
echo.

where python >nul 2>&1
if errorlevel 1 goto loi_python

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
rem safe.directory chi cho cac lenh git cua lan chay nay (ke ca git do kiem_cong.py, kiem_bundle.py goi) - khong ghi cau hinh toan may
set "GIT_CONFIG_COUNT=1"
set "GIT_CONFIG_KEY_0=safe.directory"
set "GIT_CONFIG_VALUE_0=*"
set "KHO_MOI="
if not exist ".git" set "KHO_MOI=1"
if not defined KHO_MOI git rev-parse -q --verify HEAD >nul 2>&1
if not defined KHO_MOI if errorlevel 1 set "KHO_MOI=1"
if not defined KHO_MOI goto co_kho
rem --- May moi: ma-nguon chua co kho Git -> lay ma tu bundle mot lan ---
if not exist "%GOC_DU_AN%00-ban-giao\ma-nguon-git.bundle" goto loi_bundle
if not exist ".git" git init -q -b main
git config core.autocrlf false
git config core.eol lf
git fetch -q "%GOC_DU_AN%00-ban-giao\ma-nguon-git.bundle" main "+refs/tags/*:refs/tags/*"
if errorlevel 1 goto loi_bundle
git reset -q --hard FETCH_HEAD
if errorlevel 1 goto loi_bundle
echo Da lay ma-nguon tu bundle (may chua co kho Git).
:co_kho
git config core.autocrlf false
git config core.eol lf
rem --- Cong chay tren cay lam viec: cong day du can cay da luu Git sach ---
set "CHUA_LUU="
for /f "delims=" %%L in ('git status --porcelain 2^>nul') do set "CHUA_LUU=1"
if defined CHUA_LUU if not defined NHANH goto loi_chua_luu
if defined CHUA_LUU echo [CHU Y] Cong nhanh tren cay con thay doi chua luu Git - ket qua chi de tham khao khi dang sua.
if defined CHAY_CONG_CHI_KIEM_GIT goto chi_kiem_git

if not exist "D:\BAO-MAT" mkdir "D:\BAO-MAT"
if exist "D:\BAO-MAT\tu-cam.txt" goto co_tucam
echo Chua co tep tu cam. Se mo Notepad: moi dong mot tu cam.
echo Dien xong thi luu lai va dong Notepad.
if /i "%CHE_DO%"=="tu-dong" goto loi_tucam
echo.> "D:\BAO-MAT\tu-cam.txt"
notepad "D:\BAO-MAT\tu-cam.txt"
:co_tucam
findstr /r /c:"[^ ]" "D:\BAO-MAT\tu-cam.txt" >nul 2>&1
if errorlevel 1 goto loi_tucam

if exist ".venv\Scripts\python.exe" goto co_venv
echo Tao moi truong Python lan dau, cho vai phut...
python -m venv .venv
if errorlevel 1 goto loi_venv
.venv\Scripts\python -m pip install -r requirements.lock
if errorlevel 1 goto loi_venv
:co_venv

rem --- Trinh duyet rieng cho kiem thu (L5 lan 5). K2: chi tai Chromium (can mang) khi may chua co ---
set "TD_VENV=%LOCALAPPDATA%\he-thong-phap-ly-bds\trinh-duyet-venv"
if exist "%TD_VENV%\Scripts\python.exe" goto co_td_venv
echo Chuan bi trinh duyet Chromium rieng cho kiem thu (lan dau tai khoang 150 MB)...
python -m venv "%TD_VENV%"
if errorlevel 1 goto loi_td
"%TD_VENV%\Scripts\python" -m pip install -q playwright==1.63.0
if errorlevel 1 goto loi_td
:co_td_venv
call :tim_trinh_duyet
if defined LEGAL_PORTAL_BROWSER if exist "%LEGAL_PORTAL_BROWSER%" goto co_trinh_duyet
echo May chua co Chromium cho kiem thu, dang tai (can mang)...
"%TD_VENV%\Scripts\python" -m playwright install chromium
if errorlevel 1 goto loi_td
call :tim_trinh_duyet
if not defined LEGAL_PORTAL_BROWSER goto loi_td
if not exist "%LEGAL_PORTAL_BROWSER%" goto loi_td
:co_trinh_duyet
echo Trinh duyet kiem thu: %LEGAL_PORTAL_BROWSER%

if not exist "%GOC_DU_AN%ket-qua-%DOT%\bao-cao-may-anh" mkdir "%GOC_DU_AN%ket-qua-%DOT%\bao-cao-may-anh"
rem --- Cho may ranh truoc khi chay cong (09/12/2026, loi lap n3e, b8n2d): CPU duoi 25 phan tram, bo nho ao
rem     trong tren 6 GB, khong co kiem thu khac dang chay; ba mau lien; tran 60 phut. Nguong co dinh, khong ha.
.venv\Scripts\python scripts\cho_may_ranh.py --ra "%GOC_DU_AN%ket-qua-%DOT%\bao-cao-may-anh\cho-may-ranh.json"
if errorlevel 4 goto loi_may_ban
if errorlevel 1 goto loi_cho_may
set "TEN_BC=cong_gd%GD%"
set "THAM_NHANH="
if defined NHANH set "TEN_BC=cong_gd%GD%_nhanh"
if defined NHANH set "THAM_NHANH=--nhanh"
echo.
echo Dang chay cong GD%GD% (%TEN_BC%)...
.venv\Scripts\python scripts\kiem_cong.py --gd %GD% %THAM_NHANH% --tu-cam D:\BAO-MAT\tu-cam.txt --ra "%GOC_DU_AN%ket-qua-%DOT%\bao-cao-may-anh\%TEN_BC%.json" > "%GOC_DU_AN%ket-qua-%DOT%\bao-cao-may-anh\%TEN_BC%.log" 2>&1
set "MA_THOAT=%errorlevel%"

rem --- Bundle chi con la ban sao luu: tao lai sau khi cong day du dat phan may, roi kiem ---
if defined NHANH goto sau_bundle
if not "%MA_THOAT%"=="0" goto sau_bundle
echo Phan may dat: tao lai bundle sao luu va kiem...
rem Nhanh Git dang chay cong (vd g3a-nhap): bundle chua ca nhanh do va kiem cay voi chinh nhanh do, khong co dinh main.
set "NHANH_GIT=main"
for /f "delims=" %%B in ('git rev-parse --abbrev-ref HEAD') do set "NHANH_GIT=%%B"
if /i "%NHANH_GIT%"=="HEAD" echo [CHU Y] HEAD tach roi: bundle kiem voi main; cay o commit khac main se bao khong khop, ma thoat 3. Chay cong day du tren mot nhanh.
if /i "%NHANH_GIT%"=="HEAD" set "NHANH_GIT=main"
rem REF_THEM mang san dau nhay de ten nhanh co & ^ % khong tach lenh cmd.
set REF_THEM="%NHANH_GIT%"
if /i "%NHANH_GIT%"=="main" set "REF_THEM="
git bundle create "%GOC_DU_AN%00-ban-giao\ma-nguon-git.bundle" HEAD main %REF_THEM% --tags
if errorlevel 1 goto loi_tao_bundle
.venv\Scripts\python scripts\kiem_bundle.py "%GOC_DU_AN%00-ban-giao\ma-nguon-git.bundle" --cay . --nhanh "%NHANH_GIT%" > "%GOC_DU_AN%ket-qua-%DOT%\bao-cao-may-anh\kiem-bundle.log" 2>&1
if errorlevel 1 goto loi_tao_bundle
echo Bundle sao luu khop cay lam viec (ket-qua-%DOT%\bao-cao-may-anh\kiem-bundle.log).
:sau_bundle

rem --- TINH-TRANG.md sinh lai sau moi luot cong (khong anh huong ma thoat) ---
.venv\Scripts\python scripts\sinh_tinh_trang.py --kho D:\CLAUDE --so-theo-doi "%GOC_DU_AN%SO-THEO-DOI.md" --bundle "%GOC_DU_AN%00-ban-giao\ma-nguon-git.bundle"
if errorlevel 1 echo [CHU Y] Khong sinh lai duoc TINH-TRANG.md - xem thong bao phia tren.

echo.
echo ============================================================
echo   XONG (ma thoat: %MA_THOAT%). Ket qua 30 dong cuoi:
echo ============================================================
powershell -NoProfile -Command "Get-Content -Tail 30 -Encoding UTF8 '%GOC_DU_AN%ket-qua-%DOT%\bao-cao-may-anh\%TEN_BC%.log'"
echo.
echo Da luu o: %GOC_DU_AN%ket-qua-%DOT%\bao-cao-may-anh\%TEN_BC%.log
echo Khong can gui lai; Claude tu doc ket qua. Co the dong cua so.
goto het

:tim_trinh_duyet
set "LEGAL_PORTAL_BROWSER="
"%TD_VENV%\Scripts\python" -c "from playwright.sync_api import sync_playwright as s; p=s().start(); print(p.chromium.executable_path); p.stop()" > "%TEMP%\td_duong_dan.txt" 2>nul
if errorlevel 1 exit /b 1
set /p LEGAL_PORTAL_BROWSER=<"%TEMP%\td_duong_dan.txt"
exit /b 0

:chi_kiem_git
echo Buoc Git xong. CHAY_CONG_CHI_KIEM_GIT=1 nen dung o day, khong chay cong.
set "MA_THOAT=0"
goto het

:loi_thamso
echo [LOI] Thieu ten dot. Vi du: chay-cong.bat t4b
goto het
:loi_gd
echo [LOI] Giai doan "%GD%" khong hop le. Dung 1, 2a hoac 2b.
goto het
:loi_thumuc
echo [LOI] Khong vao duoc thu muc ma-nguon.
goto het
:loi_python
echo [LOI] May chua cai Python 3.12. Cai Python roi chay lai.
goto het
:loi_tucam
echo [DUNG] Tep D:\BAO-MAT\tu-cam.txt dang trong. Dien it nhat mot tu roi chay lai.
goto het
:loi_git
echo [LOI] Cai Git that bai. Cai tay tu git-scm.com roi chay lai.
goto het
:loi_chua_luu
echo [DUNG] ma-nguon con thay doi chua luu Git. Cong day du chi chay tren cay da luu Git sach,
echo        de ket qua gan voi dung mot lan luu Git. Chua chay gi ca, khong dong vao tep nao.
echo        Luu Git roi chay lai; hoac chay cong nhanh: chay-cong.bat %DOT% tu-dong %GD% nhanh
echo        Cac tep dang thay doi:
git status --short
goto het
:loi_bundle
echo [LOI] ma-nguon chua co kho Git va khong doc duoc tep %GOC_DU_AN%00-ban-giao\ma-nguon-git.bundle de lay ma.
goto het
:loi_venv
echo [LOI] Tao moi truong Python that bai. Xoa thu muc ma-nguon\.venv roi chay lai.
goto het
:loi_td
echo [LOI] Chuan bi trinh duyet Chromium rieng that bai. Kiem tra mang Internet roi chay lai.
goto het
:loi_may_ban
echo [DUNG] May ban qua tran thoi gian cho - chua chay cong. Ly do: cac dong [DOI] phia tren va
echo        ket-qua-%DOT%\bao-cao-may-anh\cho-may-ranh.json. Dong bot ung dung hoac doi kiem thu khac xong roi chay lai.
set "MA_THOAT=4"
goto het
:loi_cho_may
echo [LOI] Khong kiem duoc tai may (scripts\cho_may_ranh.py hong). Chua chay cong.
goto het
:loi_tao_bundle
echo [LOI] Phan may dat nhung tao hoac kiem bundle sao luu that bai. Xem ket-qua-%DOT%\bao-cao-may-anh\kiem-bundle.log.
set "MA_THOAT=3"
goto sau_bundle

:het
echo.
if /i not "%CHE_DO%"=="tu-dong" pause
exit /b %MA_THOAT%
