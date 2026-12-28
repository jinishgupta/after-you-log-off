# Puts the party on three small Sprites. Needs fly 0.5.34 or later and "fly auth login".
#   .\deploy.ps1 -Org my-org            create or update everything, all private
#   .\deploy.ps1 -Org my-org -Public    also open Santa's party to everyone
#   add -SkipBuild to reuse web/dist, or -HandWritten to use the recorded scene instead of a new one
param([Parameter(Mandatory)][string]$Org, [switch]$Public, [switch]$SkipBuild, [switch]$HandWritten)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Invoke-Fly { & fly sprites @args; if ($LASTEXITCODE) { throw "fly sprites $($args -join ' ') failed" } }

if (-not (Test-Path who.json)) { throw 'Copy who.example.json to who.json and fill it in first.' }
if (-not $SkipBuild) {
  Push-Location web; if (-not (Test-Path node_modules)) { npm ci }; npm run build; $built = $LASTEXITCODE; Pop-Location
  if ($built) { throw 'The site did not build.' }
}
if (-not (Test-Path web/dist/index.html)) { throw 'web/dist is missing. Run again without -SkipBuild.' }

$sprites = [ordered]@{
  'party-github'   = @{ guest = 'github';   limit = 1; labels = @('party-guest', 'uses-github') }
  'party-calendar' = @{ guest = 'calendar'; limit = 1; labels = @('party-guest', 'uses-calendar') }
  'party-notion'   = @{ guest = 'notion';   limit = 2; labels = @('party-host', 'uses-notion') }
}
$existing = (& fly sprites list -o $Org) -join "`n"
if ($LASTEXITCODE) { throw 'Could not list Sprites. Check the org name and that fly is up to date.' }
$pack = @('host', 'guests', 'fixtures', 'tools', 'who.json', 'run_party.sh', 'web/dist')
if (Test-Path data/voices) { $pack += 'data/voices' }
tar -cf party.tar --exclude=__pycache__ $pack
if ($LASTEXITCODE) { throw 'Could not pack the files.' }

foreach ($name in $sprites.Keys) {
  $s = $sprites[$name]
  if ($existing -notmatch "\b$name\b") {
    Invoke-Fly create -o $Org $name --max-cpus 2 --max-ram-gb 4 --skip-console
    foreach ($label in $s.labels) { Invoke-Fly labels add -o $Org $label $name }
  }
  # A Sprite stops at its limit. Together they stay under Fly's $5 a month.
  Invoke-Fly spend-limit set -o $Org $name $s.limit
  Invoke-Fly file push -o $Org -s $name party.tar /tmp/party.tar
  Invoke-Fly exec -o $Org -s $name '--' sh -c 'mkdir -p ~/party && tar -xf /tmp/party.tar -C ~/party'
  Invoke-Fly services register -o $Org $name facts --port 8090 --protocol http --restart always '--' sh -c "cd ~/party && GUEST=$($s.guest) HOST=0.0.0.0 PORT=8090 exec python3 guests/serve.py"
  Invoke-Fly services restart -o $Org $name facts  # registering the same service again keeps the old code running
}
Remove-Item party.tar

# Only the host may ask the guests for facts.
if (((& fly sprites grants list -o $Org) -join "`n") -notmatch 'host-asks-guests') {
  Invoke-Fly grants create -o $Org host-asks-guests --service facts --source-label party-host --target-label party-guest
}
Invoke-Fly services register -o $Org party-notion http --port 8080 --protocol http --restart always '--' sh -c 'cd ~/party && PARTY=santa HOST=0.0.0.0 PORT=8080 exec python3 host/server.py'
if ((Get-Content who.json -Raw | ConvertFrom-Json).me) {
  Invoke-Fly services register -o $Org party-notion me --port 8081 --protocol http --restart always '--' sh -c 'cd ~/party && PARTY=me HOST=0.0.0.0 PORT=8081 exec python3 host/server.py'
  Invoke-Fly services restart -o $Org party-notion me
}
Invoke-Fly services restart -o $Org party-notion http
Invoke-Fly exec -o $Org -s party-notion --timeout 5m '--' sh -c "cd ~/party && sh run_party.sh santa$(if ($HandWritten) { ' --hand-written' })"
if ($Public) { Invoke-Fly config update -o $Org party-notion --url-auth public }
Invoke-Fly url -o $Org party-notion
