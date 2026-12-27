# Presses buttons, picks fields and opens apps, once the person has switched control on. hands.py decides what is allowed.
# It works through the names Windows gives to screen readers, so the pointer never moves. What is written in a field is never read.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, WindowsBase
$A = [Windows.Automation.AutomationElement]; $T = [Windows.Automation.ControlType]
$kinds = $T::Button, $T::SplitButton, $T::Hyperlink, $T::TabItem, $T::MenuItem, $T::CheckBox, $T::RadioButton, $T::ComboBox, $T::Edit, $T::ListItem, $T::TreeItem
$any = New-Object Windows.Automation.OrCondition ([Windows.Automation.Condition[]]@($kinds | ForEach-Object { New-Object Windows.Automation.PropertyCondition $A::ControlTypeProperty, $_ }))
$wanted = New-Object Windows.Automation.AndCondition ([Windows.Automation.Condition[]]@((New-Object Windows.Automation.PropertyCondition $A::IsOffscreenProperty, $false), (New-Object Windows.Automation.PropertyCondition $A::IsEnabledProperty, $true), $any))
$fetch = New-Object Windows.Automation.CacheRequest
foreach ($p in $A::NameProperty, $A::BoundingRectangleProperty, $A::ControlTypeProperty, $A::IsPasswordProperty) { $fetch.Add($p) }
$screen = $A::RootElement.Current.BoundingRectangle
$script:items = @(); $script:round = 0

function Get-Kind($type) { $type.ProgrammaticName -replace '^ControlType\.', '' }
function Get-Process-Name($e) { try { (Get-Process -Id $e.Current.ProcessId).ProcessName } catch { '' } }

function Get-Things($window) {
    $root = $A::FromHandle([IntPtr][long]$window); $address = ''; $found = @(); $script:items = @(); $script:round++
    $scope = $fetch.Activate()
    try { $all = $root.FindAll([Windows.Automation.TreeScope]::Descendants, $wanted) } finally { $scope.Dispose() }
    foreach ($c in $all) {
        if ($found.Count -ge 250) { break }
        $r = $c.Cached.BoundingRectangle; $kind = Get-Kind $c.Cached.ControlType
        if ($r.IsEmpty -or $r.Width -lt 4 -or $r.Height -lt 4) { continue }
        if ($kind -eq 'Edit' -and $c.Cached.Name -like 'Address and search bar*') {
            try { $address = $c.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value } catch { }
        }
        $script:items += $c
        $found += , @("$($c.Cached.Name)", (($r.X - $screen.X) / $screen.Width), (($r.Y - $screen.Y) / $screen.Height), ($r.Width / $screen.Width), ($r.Height / $screen.Height), $kind, [bool]$c.Cached.IsPassword)
    }
    @{ things = $found; round = $script:round; address = "$address"; title = "$($root.Current.Name)"; app = (Get-Process-Name $root) }
}

# The thing they chose, but only if the list is the newest one and it still has the same name.
function Get-Chosen($m) {
    if ($m.round -ne $script:round -or $m.at -lt 0 -or $m.at -ge $script:items.Count) { return $null }
    $e = $script:items[$m.at]
    if ("$($e.Current.Name)" -cne $m.name -or -not $e.Current.IsEnabled) { return $null }
    $e
}
function Push-Thing($m) {
    $e = Get-Chosen $m
    if (-not $e) { return @{ ok = $false; gone = $true } }
    $kind = Get-Kind $e.Current.ControlType; $p = $null
    if ($kind -eq 'Edit') { $e.SetFocus(); return @{ ok = $true } }
    $order = switch ($kind) {
        'CheckBox' { 'Toggle', 'Invoke' }
        { $_ -in 'RadioButton', 'TabItem' } { 'SelectionItem', 'Invoke' }
        'ComboBox' { 'ExpandCollapse', 'Invoke' }
        default { 'Invoke', 'ExpandCollapse', 'SelectionItem', 'Toggle' }
    }
    foreach ($o in $order) {
        $pattern = ([type]"Windows.Automation.${o}Pattern")::Pattern
        if (-not $e.TryGetCurrentPattern($pattern, [ref]$p)) { continue }
        switch ($o) {
            'Invoke' { $p.Invoke() }
            'Toggle' { $p.Toggle() }
            'SelectionItem' { $p.Select() }
            'ExpandCollapse' { if ($p.Current.ExpandCollapseState -eq 'Expanded') { $p.Collapse() } else { $p.Expand() } }
        }
        return @{ ok = $true }
    }
    @{ ok = $false }
}
function Set-Field($m) {
    $e = Get-Chosen $m
    if (-not $e) { return @{ ok = $false; gone = $true } }
    $e.SetFocus(); @{ ok = $true }
}
# What the keyboard would write into now. Only its name and kind are looked at.
function Get-Focus {
    $e = $A::FocusedElement
    if (-not $e) { return @{ writable = $false } }
    $kind = Get-Kind $e.Current.ControlType; $p = $null; $app = Get-Process-Name $e
    $writable = $kind -in 'Edit', 'ComboBox', 'Document' -or [bool]$e.GetCurrentPropertyValue($A::IsTextPatternAvailableProperty)
    if ($e.TryGetCurrentPattern([Windows.Automation.ValuePattern]::Pattern, [ref]$p)) { $writable = $writable -and -not $p.Current.IsReadOnly }
    elseif ($kind -eq 'Document' -and $app -in 'chrome', 'msedge', 'firefox', 'brave', 'opera') { $writable = $false }
    @{ name = "$($e.Current.Name)"; kind = $kind; password = [bool]$e.Current.IsPassword; writable = [bool]$writable; app = $app }
}
function Get-Open {
    $list = @(Get-Process | Where-Object { $_.MainWindowHandle -ne 0 -and $_.MainWindowTitle } | ForEach-Object { , @("$($_.ProcessName)", "$($_.MainWindowTitle)", [long]$_.MainWindowHandle) })
    @{ windows = $list }
}
function Get-Apps { @{ apps = @(Get-StartApps | ForEach-Object { , @("$($_.Name)", "$($_.AppID)") }) } }
function Open-App($id) {
    if (-not (Get-StartApps | Where-Object { $_.AppID -ceq $id })) { return @{ ok = $false } }
    Start-Process explorer.exe "shell:AppsFolder\$id"; @{ ok = $true }
}

$link = New-Object Net.Sockets.TcpClient '127.0.0.1', ([int]$env:JARVIS_PORT)
$utf8 = New-Object Text.UTF8Encoding $false
$reader = New-Object IO.StreamReader $link.GetStream(), $utf8
$writer = New-Object IO.StreamWriter $link.GetStream(), $utf8; $writer.AutoFlush = $true
$writer.WriteLine($env:JARVIS_KEY); $writer.WriteLine('ready')
while ($null -ne ($line = $reader.ReadLine())) {
    try {
        $m = $line | ConvertFrom-Json
        $answer = switch ($m.do) {
            'things' { Get-Things $m.window } 'push' { Push-Thing $m } 'field' { Set-Field $m } 'focus' { Get-Focus }
            'windows' { Get-Open } 'apps' { Get-Apps } 'app' { Open-App $m.id } default { @{ error = 'unknown' } }
        }
    } catch { $answer = @{ error = "$_" } }
    $writer.WriteLine((ConvertTo-Json -Compress -Depth 4 -InputObject $answer))
}
