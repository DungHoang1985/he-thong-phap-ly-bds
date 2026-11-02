# Mở .doc bằng một Word riêng, lưu .docx. Chờ giờ và dừng khi treo do chuyen_doi_tep.py lo.
param([string]$Vao, [string]$Ra)
$w = New-Object -ComObject Word.Application
$w.Visible = $true
$w.DisplayAlerts = 0
$w.Options.Pagination = $false
$w.Options.CheckSpellingAsYouType = $false
$w.Options.CheckGrammarAsYouType = $false
$d = $w.Documents.Open($Vao, $false, $true, $false)
$d.SaveAs2($Ra, 16)
$d.Close(0)
$w.Quit()
