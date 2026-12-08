# Deploy the current git HEAD to a Hugging Face Space (Docker SDK).
#
# Usage (from the repository root):
#   $env:HF_TOKEN = "hf_..."          # create at https://huggingface.co/settings/tokens (write scope)
#   .\scripts\deploy_hf_space.ps1 -Space "<username>/medverify-ai"
#
# Optional:
#   -Public          create a public Space (default is private)
#   -SkipCreate      do not create the Space if it is missing
#
# The token is never written to disk or printed. Only committed files are
# deployed, so commit your changes first.

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Space,

    [string]$Token = $env:HF_TOKEN,

    [switch]$Public,

    [switch]$SkipCreate
)

$ErrorActionPreference = "Stop"

if ($Space -notmatch "^[^/]+/[^/]+$") {
    throw "Space must look like '<username>/<space-name>' (for example 'alice/medverify-ai')."
}

if (-not $Token) {
    $secure = Read-Host -AsSecureString "Hugging Face token (write access)"
    $Token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR(
        [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    )
}
if (-not $Token) {
    throw "A Hugging Face token with write access is required."
}

$root = Split-Path -Parent $PSScriptRoot
$owner, $name = $Space.Split("/", 2)
$headers = @{ Authorization = "Bearer $Token" }

# Resolve the token owner so we know whether to create the Space under a user
# account or an organisation.
$username = "hf"
try {
    $who = Invoke-RestMethod -Uri "https://huggingface.co/api/whoami-v2" -Headers $headers
    if ($who.name) { $username = $who.name }
} catch {
    throw "Could not authenticate with Hugging Face. Check that the token has write access."
}

if (-not $SkipCreate) {
    try {
        Invoke-RestMethod -Uri "https://huggingface.co/api/spaces/$Space" -Headers $headers | Out-Null
        Write-Host "Space exists: $Space"
    } catch {
        Write-Host "Creating Space $Space ..."
        $body = @{
            type    = "space"
            name    = $name
            sdk     = "docker"
            private = (-not $Public.IsPresent)
        }
        if ($owner -ne $username) {
            $body.organization = $owner
        }
        Invoke-RestMethod -Method Post `
            -Uri "https://huggingface.co/api/repos/create" `
            -Headers $headers `
            -ContentType "application/json" `
            -Body ($body | ConvertTo-Json) | Out-Null
    }
}

$temp = Join-Path $env:TEMP ("medverify-space-" + [guid]::NewGuid().ToString("N"))
$zip = "$temp.zip"

try {
    New-Item -ItemType Directory -Path $temp | Out-Null

    Write-Host "Packaging committed files ..."
    & git -C $root archive --format=zip -o $zip HEAD
    if ($LASTEXITCODE -ne 0) { throw "git archive failed. Commit your changes first." }

    Expand-Archive -Path $zip -DestinationPath $temp -Force

    # Hugging Face needs the Space metadata in the repository README.
    Copy-Item (Join-Path $root "space\README.md") (Join-Path $temp "README.md") -Force

    & git -C $temp init -b main | Out-Null
    & git -C $temp add -A
    & git -C $temp -c user.name="MedVerify Deploy" -c user.email="deploy@medverify.local" `
        commit -m "Deploy MedVerify AI to Hugging Face Spaces" | Out-Null

    $basic = [Convert]::ToBase64String(
        [Text.Encoding]::UTF8.GetBytes("$username`:$Token")
    )
    Write-Host "Pushing snapshot to $Space ..."
    & git -C $temp -c http.extraheader="Authorization: Basic $basic" `
        push --force "https://huggingface.co/spaces/$Space" main
    if ($LASTEXITCODE -ne 0) { throw "git push to the Space failed." }

    Write-Host ""
    Write-Host "Deployed. Open: https://huggingface.co/spaces/$Space"
    Write-Host "The first Docker build installs PyTorch/EasyOCR and can take 5-15 minutes."
} finally {
    Remove-Item $zip -Force -ErrorAction SilentlyContinue
    Remove-Item $temp -Recurse -Force -ErrorAction SilentlyContinue
}
