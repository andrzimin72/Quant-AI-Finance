# =============================================================================
# quantai.ps1 — PowerShell Completion for QuantAI-Finance-Engine
# =============================================================================
# Installation:
#   1. Add to $PROFILE:
#      . $PSScriptRoot\quantai.ps1
#   2. Or copy to $PROFILE directory
#
# Author: Andre Zimin
# Version: 2.0.0
# =============================================================================

# =============================================================================
# HELPER: Find Makefile
# =============================================================================
function Find-QuantaiMakefile {
    $dir = Get-Location
    while ($dir.Path -ne $dir.ProviderInfo.Home) {
        $makefile = Join-Path $dir.Path "Makefile"
        if (Test-Path $makefile) {
            return $makefile
        }
        $dir = Split-Path $dir.Path -Parent
        if (-not $dir) { break }
    }
    return $null
}

# =============================================================================
# HELPER: Parse targets from Makefile
# =============================================================================
function Get-QuantaiTargets {
    param([string]$Makefile)
    
    if (-not (Test-Path $Makefile)) { return @() }
    
    $content = Get-Content $Makefile
    $targets = @()
    
    foreach ($line in $content) {
        if ($line -match '^([a-zA-Z0-9_-]+):.*?##\s+(.+)$') {
            $targets += [PSCustomObject]@{
                Name = $matches[1]
                Description = $matches[2]
            }
        }
    }
    
    return $targets | Sort-Object Name -Unique
}

# =============================================================================
# COMPLETION FOR 'make'
# =============================================================================
Register-ArgumentCompleter -Native -CommandName make -ScriptBlock {
    param($wordToComplete, $commandAst, $cursorPosition)
    
    $makefile = Find-QuantaiMakefile
    if (-not $makefile) { return }
    
    $targets = Get-QuantaiTargets -Makefile $makefile
    
    $targets | Where-Object { $_.Name -like "$wordToComplete*" } | ForEach-Object {
        [System.Management.Automation.CompletionResult]::new(
            $_.Name,
            $_.Name,
            'ParameterValue',
            "$($_.Name) — $($_.Description)"
        )
    }
}

# =============================================================================
# COMPLETION FOR 'qai' ALIAS
# =============================================================================
if (Get-Command qai -ErrorAction SilentlyContinue) {
    Register-ArgumentCompleter -Native -CommandName qai -ScriptBlock {
        param($wordToComplete, $commandAst, $cursorPosition)
        
        $makefile = Find-QuantaiMakefile
        if (-not $makefile) { return }
        
        $targets = Get-QuantaiTargets -Makefile $makefile
        
        $targets | Where-Object { $_.Name -like "$wordToComplete*" } | ForEach-Object {
            [System.Management.Automation.CompletionResult]::new(
                $_.Name,
                $_.Name,
                'ParameterValue',
                "$($_.Name) — $($_.Description)"
            )
        }
    }
}

# =============================================================================
# COMPLETION FOR 'quantai' CLI
# =============================================================================
Register-ArgumentCompleter -CommandName quantai -ParameterName command -ScriptBlock {
    param($commandName, $parameterName, $wordToComplete, $commandAst, $cursorPosition)
    
    $commands = @(
        @{ Name = 'demo'; Description = 'Run interactive demo' }
        @{ Name = 'api'; Description = 'Start FastAPI backend' }
        @{ Name = 'dashboard'; Description = 'Start Streamlit dashboard' }
        @{ Name = 'infra'; Description = 'Start infrastructure' }
        @{ Name = 'test'; Description = 'Run tests' }
        @{ Name = 'lint'; Description = 'Run linters' }
        @{ Name = 'format'; Description = 'Format code' }
        @{ Name = 'health'; Description = 'Check system health' }
        @{ Name = 'status'; Description = 'Show service status' }
        @{ Name = 'clean'; Description = 'Clean artifacts' }
        @{ Name = 'backup'; Description = 'Backup data' }
        @{ Name = 'restore'; Description = 'Restore from backup' }
        @{ Name = 'version'; Description = 'Show version' }
        @{ Name = 'help'; Description = 'Show help' }
    )
    
    $commands | Where-Object { $_.Name -like "$wordToComplete*" } | ForEach-Object {
        [System.Management.Automation.CompletionResult]::new(
            $_.Name,
            $_.Name,
            'ParameterValue',
            "$($_.Name) — $($_.Description)"
        )
    }
}

# =============================================================================
# HELPER FUNCTION: List all commands
# =============================================================================
function Show-QuantaiCommands {
    $makefile = Find-QuantaiMakefile
    if (-not $makefile) {
        Write-Host "❌ No Makefile found" -ForegroundColor Red
        return
    }
    
    Write-Host ""
    Write-Host "📋 Available QuantAI Commands:" -ForegroundColor Cyan
    Write-Host ("═" * 70) -ForegroundColor Cyan
    Write-Host ""
    
    $targets = Get-QuantaiTargets -Makefile $makefile
    
    foreach ($target in $targets) {
        Write-Host "  " -NoNewline
        Write-Host $target.Name.PadRight(22) -ForegroundColor Yellow -NoNewline
        Write-Host $target.Description
    }
    
    Write-Host ""
}

# Create alias
Set-Alias -Name quantai-list -Value Show-QuantaiCommands

# =============================================================================
# NOTES
# =============================================================================
# <#
# .SYNOPSIS
#   PowerShell completion for QuantAI-Finance-Engine
# 
# .DESCRIPTION
#   Provides tab completion for make targets and the quantai CLI.
#   Parses Makefile ## comments for descriptions.
#
# .EXAMPLE
#   make <TAB>              # Show all targets
#   make local-ci-<TAB>     # Show local-ci-* commands
#   quantai-list            # List all commands
#
# .LINK
#   https://github.com/andrzimin72/Quant-AI-Finance
# #>