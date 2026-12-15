# build.ps1 — gera manifest.txt, extension.json e Simetria_IngeTrazo_v<VERSÃO>.zip (Windows).
# Uso: clique direito ▸ "Executar com o PowerShell", ou no terminal do VS Code:
#   powershell -ExecutionPolicy Bypass -File .\build.ps1
# A versão vem de __version__ em simetria/__init__.py: mude lá a cada versão nova.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$Utf8 = New-Object System.Text.UTF8Encoding($false)   # UTF-8 sem BOM

function Write-Text([string]$Path, [string]$Text) {
    $full = Join-Path $PSScriptRoot $Path
    [System.IO.File]::WriteAllText($full, $Text.Replace("`r`n", "`n"), $Utf8)
}

# Arquivos de uma pasta, com caminho relativo usando "/", em ordem.
function Get-RelFiles([string]$Dir) {
    $base = (Resolve-Path -LiteralPath $Dir).Path.TrimEnd('\', '/')
    [string[]]$rel = @(Get-ChildItem -LiteralPath $base -Recurse -File -Force |
        Where-Object { $_.FullName -notmatch '[\\/]__pycache__[\\/]' } |
        ForEach-Object { $_.FullName.Substring($base.Length + 1).Replace('\', '/') })
    [Array]::Sort($rel, [StringComparer]::Ordinal)
    $rel
}

# Zip com nomes internos usando "/" (o Compress-Archive antigo usa "\" e
# o IngeTrazo pode não reconhecer).
function New-Zip([string]$ZipName, [string[]]$Items) {
    $zipPath = Join-Path $PSScriptRoot $ZipName
    if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath }
    $zip = [System.IO.Compression.ZipFile]::Open($zipPath, 'Create')
    try {
        foreach ($item in $Items) {
            $src = Join-Path $PSScriptRoot $item
            if (Test-Path -LiteralPath $src -PathType Container) {
                foreach ($rel in Get-RelFiles $src) {
                    [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                        $zip, (Join-Path $src $rel), "$item/$rel")
                }
            } else {
                [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $src, $item)
            }
        }
    } finally { $zip.Dispose() }
}

$init = [System.IO.File]::ReadAllText((Join-Path $PSScriptRoot 'simetria/__init__.py'))
if ($init -notmatch '__version__ = "([^"]+)"') { throw 'Versão não encontrada em simetria/__init__.py' }
$ver = $Matches[1]

$cache = Join-Path $PSScriptRoot 'simetria/__pycache__'
if (Test-Path -LiteralPath $cache) { Remove-Item -LiteralPath $cache -Recurse -Force }
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'LEIA-ME.md'), (Join-Path $PSScriptRoot 'LICENSE') `
          -Destination (Join-Path $PSScriptRoot 'simetria') -Force

Write-Text 'simetria/extension.json' @"
{
  "id": "simetria",
  "name": "Simetria",
  "version": "$ver",
  "summary": "Simetria ao vivo: plano arrastável e girável, corte de um lado e solda da costura.",
  "ingetrazo": "0.6.5"
}

"@

$files = Get-RelFiles 'simetria' | Where-Object { $_ -ne 'manifest.txt' -and $_ -ne 'extension.json' }
Write-Text 'simetria/manifest.txt' (((@("# simetria $ver") + $files) -join "`n") + "`n")

Get-ChildItem -LiteralPath $PSScriptRoot -Filter 'Simetria_IngeTrazo_v*.zip' | Remove-Item
New-Zip "Simetria_IngeTrazo_v$ver.zip" @('simetria')
Write-Host "Gerado: Simetria_IngeTrazo_v$ver.zip"
$sha = (Get-FileHash -Algorithm SHA256 (Join-Path $PSScriptRoot "Simetria_IngeTrazo_v$ver.zip")).Hash.ToLower()
Write-Host "sha256 (para a ficha do catálogo): $sha"
