[CmdletBinding()]
param(
    [Parameter(Mandatory)][decimal]$Baseline,
    [Parameter(Mandatory)][decimal]$Candidate,
    [Parameter(Mandatory)][ValidateSet('Higher','Lower')][string]$Direction,
    [Parameter(Mandatory)][decimal]$Tolerance
)

if ($Tolerance -lt 0) { throw 'Tolerance must be non-negative.' }
$delta = $Candidate - $Baseline
$regression = if ($Direction -eq 'Higher') { -$delta } else { $delta }
[pscustomobject]@{
    Baseline = $Baseline
    Candidate = $Candidate
    Delta = $delta
    Tolerance = $Tolerance
    Passed = $regression -le $Tolerance
}
