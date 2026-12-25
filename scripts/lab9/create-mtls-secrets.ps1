param(
    [string]$CertificateDirectory = "",
    [string]$Context = "minikube",
    [string]$Namespace = "default"
)

$ErrorActionPreference = "Stop"

$root = (Resolve-Path "$PSScriptRoot/../..").Path

if (-not $CertificateDirectory) {
    $CertificateDirectory = Join-Path $root "runtime-data/lab9-mtls"
}

$certDir = (Resolve-Path $CertificateDirectory).Path

$requiredFiles = @(
    "ca.crt",
    "shipping.crt",
    "shipping.key",
    "order.crt",
    "order.key"
)

foreach ($file in $requiredFiles) {
    if (-not (Test-Path (Join-Path $certDir $file) -PathType Leaf)) {
        throw "Missing certificate file: $file"
    }
}

function Ensure-Secret {
    param(
        [string]$Name,
        [string]$Type,
        [hashtable]$Files
    )

    $raw = kubectl --context $Context -n $Namespace `
        get secret $Name --ignore-not-found -o json

    if ($LASTEXITCODE -ne 0) {
        throw "Cannot inspect secret: $Name"
    }

    if ($raw) {
        $existing = $raw | ConvertFrom-Json

        if ($existing.type -ne $Type) {
            throw "Unexpected secret type: $Name"
        }

        foreach ($key in $Files.Keys) {
            $expected = [Convert]::ToBase64String(
                [System.IO.File]::ReadAllBytes($Files[$key])
            )

            if ($existing.data.$key -cne $expected) {
                throw "Secret mismatch: $Name. Controlled rotation required."
            }
        }

        Write-Host "VERIFIED: $Name"
        return
    }

    $data = @{}

    foreach ($key in $Files.Keys) {
        $data[$key] = [Convert]::ToBase64String(
            [System.IO.File]::ReadAllBytes($Files[$key])
        )
    }

    $manifest = @{
        apiVersion = "v1"
        kind = "Secret"
        metadata = @{
            name = $Name
            namespace = $Namespace
        }
        type = $Type
        data = $data
    }

    $manifest | ConvertTo-Json -Depth 10 -Compress |
        kubectl --context $Context -n $Namespace create -f -

    if ($LASTEXITCODE -ne 0) {
        throw "Secret creation failed: $Name"
    }

    Write-Host "CREATED: $Name"
}

Ensure-Secret `
    -Name "lab9-mtls-ca" `
    -Type "Opaque" `
    -Files @{
        "ca.crt" = Join-Path $certDir "ca.crt"
    }

Ensure-Secret `
    -Name "shipping-mtls-server" `
    -Type "kubernetes.io/tls" `
    -Files @{
        "tls.crt" = Join-Path $certDir "shipping.crt"
        "tls.key" = Join-Path $certDir "shipping.key"
    }

Ensure-Secret `
    -Name "order-mtls-client" `
    -Type "kubernetes.io/tls" `
    -Files @{
        "tls.crt" = Join-Path $certDir "order.crt"
        "tls.key" = Join-Path $certDir "order.key"
    }

Write-Host "ALL MTLS SECRETS READY"