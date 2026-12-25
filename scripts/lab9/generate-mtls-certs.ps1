param(
    [string]$OutputDirectory = ""
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path "$PSScriptRoot/../..").Path

if (-not $OutputDirectory) {
    $OutputDirectory = Join-Path $root "runtime-data/lab9-mtls"
}

New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$certDir = (Resolve-Path $OutputDirectory).Path

if (Get-ChildItem $certDir -Force) {
    throw "Directory not empty. Existing certificates protected."
}

$extensions = @"
[server_cert]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = @server_names

[server_names]
DNS.1 = shipping-mtls-service
DNS.2 = shipping-mtls-service.default
DNS.3 = shipping-mtls-service.default.svc
DNS.4 = shipping-mtls-service.default.svc.cluster.local

[client_cert]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = clientAuth
subjectAltName = DNS:order-service
"@

[System.IO.File]::WriteAllText(
    (Join-Path $certDir "extensions.cnf"),
    $extensions,
    [System.Text.UTF8Encoding]::new($false)
)

$dockerfile = @"
FROM alpine:3.22
RUN apk add --no-cache openssl
ENTRYPOINT ["openssl"]
"@

$dockerfile | docker build -t dsbd-openssl:lab9 -f - $certDir

if ($LASTEXITCODE -ne 0) {
    throw "OpenSSL image build failed."
}

function Invoke-OpenSSL {
    docker run --rm `
        --mount "type=bind,source=$certDir,target=/certs" `
        -w /certs dsbd-openssl:lab9 @args

    if ($LASTEXITCODE -ne 0) {
        throw "OpenSSL command failed."
    }
}

Invoke-OpenSSL req -x509 -newkey rsa:3072 `
    -nodes -sha256 -days 365 `
    -keyout ca.key -out ca.crt `
    -subj "/CN=DSBD-LAB9-CA" `
    -addext "basicConstraints=critical,CA:TRUE,pathlen:0" `
    -addext "keyUsage=critical,keyCertSign,cRLSign"

Invoke-OpenSSL req -new -newkey rsa:2048 `
    -nodes -sha256 `
    -keyout shipping.key -out shipping.csr `
    -subj "/CN=shipping-mtls-service"

Invoke-OpenSSL x509 -req `
    -in shipping.csr `
    -CA ca.crt -CAkey ca.key -CAcreateserial `
    -out shipping.crt -days 90 -sha256 `
    -extfile extensions.cnf -extensions server_cert

Invoke-OpenSSL req -new -newkey rsa:2048 `
    -nodes -sha256 `
    -keyout order.key -out order.csr `
    -subj "/CN=order-service"

Invoke-OpenSSL x509 -req `
    -in order.csr `
    -CA ca.crt -CAkey ca.key -CAserial ca.srl `
    -out order.crt -days 90 -sha256 `
    -extfile extensions.cnf -extensions client_cert

Invoke-OpenSSL verify `
    -CAfile ca.crt -purpose sslserver `
    -verify_hostname shipping-mtls-service shipping.crt

Invoke-OpenSSL verify `
    -CAfile ca.crt -purpose sslclient order.crt

Write-Host "CERTIFICATES GENERATED AND VERIFIED"
Write-Host "Directory: $certDir"