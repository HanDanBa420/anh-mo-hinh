# Hoi thu muc luu do tai ve, ghi vao da_cai.txt. cai_dat.bat goi file nay.
param([Parameter(Mandatory=$true)][string]$Goc, [string]$Thu = "")
$ErrorActionPreference = "Stop"
$Goc = [IO.Path]::GetFullPath($Goc).TrimEnd("\"); $ghi = Join-Path $Goc "da_cai.txt"; $ten = "xuong_mo_hinh_tai_ve"
if (Test-Path -LiteralPath $ghi) {
  $cu = [IO.File]::ReadAllText($ghi).Trim(); $d = if ([IO.Path]::IsPathRooted($cu)) { $cu } else { Join-Path $Goc $cu }
  if ($cu -and (Test-Path -LiteralPath $d)) { Write-Host "Dung tiep noi luu cu: $d"; exit 0 }
}
while ($true) {
  if ($Thu) { $chon = $Thu } else {
    Add-Type -AssemblyName System.Windows.Forms
    $h = New-Object System.Windows.Forms.FolderBrowserDialog
    $h.Description = "Chon noi luu Python va mau AI tai ve (can khoang 5 GB trong). De nguyen va bam OK = luu ngay trong thu muc phan mem."
    $h.ShowNewFolderButton = $true; $h.SelectedPath = $Goc
    $cha = New-Object System.Windows.Forms.Form -Property @{ TopMost = $true; ShowInTaskbar = $false }
    $kq = $h.ShowDialog($cha); $cha.Dispose()
    if ($kq -ne [System.Windows.Forms.DialogResult]::OK) { Write-Host "Da huy, chua cai gi."; exit 1 }
    $chon = $h.SelectedPath
  }
  $d = if ((Split-Path $chon -Leaf) -eq $ten) { $chon } else { [IO.Path]::Combine($chon, $ten) }
  $loi = ""
  try {
    New-Item -ItemType Directory -Force -Path $d | Out-Null
    [IO.File]::WriteAllText((Join-Path $d "cua_xuong_mo_hinh.txt"), "Do tai ve cua Xuong edit mo hinh. Go bang go_cai_dat.bat trong thu muc phan mem.")
    $trong = (New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($d))).AvailableFreeSpace / 1GB
    if ($trong -lt 5) { $loi = "O nay chi con {0:N1} GB trong, can khoang 5 GB." -f $trong }
  } catch { $loi = "Khong ghi duoc vao thu muc nay: " + $_.Exception.Message }
  if (-not $loi) { break }
  Write-Host $loi
  Remove-Item -LiteralPath ([IO.Path]::Combine($d, "cua_xuong_mo_hinh.txt")) -ErrorAction SilentlyContinue
  if ((Test-Path -LiteralPath $d) -and -not (Get-ChildItem -LiteralPath $d -Force)) { Remove-Item -LiteralPath $d }
  if ($Thu) { exit 1 }
  Write-Host "Hay chon thu muc khac."
}
$luu = if ($d.StartsWith($Goc + "\", [StringComparison]::OrdinalIgnoreCase)) { $d.Substring($Goc.Length + 1) } else { $d }
[IO.File]::WriteAllText($ghi, $luu + "`r`n", (New-Object Text.UTF8Encoding $false))
Write-Host "Luu vao: $d"
exit 0
