# Lists the buttons, links and tabs of the window in front, with their exact places, as Windows gives them to screen readers.
# It can also scroll the page, go back, and open a link or tab, but only on stationhouse.ai and never a button. Those come
# after someone says so aloud. No mouse or key press is ever faked. What someone typed into a box is never read, except the address bar of a browser.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, WindowsBase
$A = [Windows.Automation.AutomationElement]; $T = [Windows.Automation.ControlType]
$kinds = $T::Button, $T::Hyperlink, $T::TabItem, $T::MenuItem, $T::CheckBox, $T::RadioButton, $T::ComboBox, $T::Edit
$any = New-Object Windows.Automation.OrCondition ([Windows.Automation.Condition[]]@($kinds | ForEach-Object { New-Object Windows.Automation.PropertyCondition $A::ControlTypeProperty, $_ }))
$wanted = New-Object Windows.Automation.AndCondition ([Windows.Automation.Condition[]]@((New-Object Windows.Automation.PropertyCondition $A::IsOffscreenProperty, $false), $any))
$fetch = New-Object Windows.Automation.CacheRequest
foreach ($p in $A::NameProperty, $A::BoundingRectangleProperty, $A::ControlTypeProperty) { $fetch.Add($p) }
$never = '\b(start|claim|join|leave|submit|post|send|delete|remove|drop|approve|merge|publish|buy|pay|sign|log ?(in|out)|accept|invite|vote)\b'
$screen = $A::RootElement.Current.BoundingRectangle

function Get-Controls($window) {
    $address = ''; $found = @()
    $scope = $fetch.Activate()
    try { $all = $A::FromHandle([IntPtr][long]$window).FindAll([Windows.Automation.TreeScope]::Descendants, $wanted) } finally { $scope.Dispose() }
    foreach ($c in $all) {
        if ($found.Count -ge 200) { break }
        $name = $c.Cached.Name; $r = $c.Cached.BoundingRectangle
        if (-not $name -or $r.IsEmpty -or $r.Width -lt 4 -or $r.Height -lt 4) { continue }
        if ($c.Cached.ControlType -eq $T::Edit -and $name -like 'Address and search bar*') {
            try { $address = $c.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value } catch { }
        }
        $found += , @($name, (($r.X - $screen.X) / $screen.Width), (($r.Y - $screen.Y) / $screen.Height), ($r.Width / $screen.Width), ($r.Height / $screen.Height))
    }
    @{ controls = $found; address = "$address" }
}

function Test-Site($root) {
    $edit = New-Object Windows.Automation.PropertyCondition $A::ControlTypeProperty, $T::Edit
    foreach ($e in $root.FindAll([Windows.Automation.TreeScope]::Descendants, $edit)) {
        if ($e.Current.Name -like 'Address and search bar*') {
            return $e.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value -match '^(https?://)?(www\.)?stationhouse\.ai(/|$)'
        }
    }
    $false
}
function Get-Page($window) {
    # The address of a Stationhouse page, and nothing about any other page.
    $bar = New-Object Windows.Automation.AndCondition ([Windows.Automation.Condition[]]@((New-Object Windows.Automation.PropertyCondition $A::NameProperty, 'Address and search bar'), (New-Object Windows.Automation.PropertyCondition $A::ControlTypeProperty, $T::Edit)))
    $e = $A::FromHandle([IntPtr][long]$window).FindFirst([Windows.Automation.TreeScope]::Descendants, $bar)
    $address = if ($e) { $e.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value } else { '' }
    if ($address -notmatch '^(https?://)?(www\.)?stationhouse\.ai(/|$)') { $address = '' }
    @{ address = "$address" }
}
function Open-Named($window, $name) {
    $root = $A::FromHandle([IntPtr][long]$window)
    if ($name -match $never -or -not (Test-Site $root)) { return @{ ok = $false } }
    $links = New-Object Windows.Automation.OrCondition ([Windows.Automation.Condition[]]@($T::Hyperlink, $T::TabItem | ForEach-Object { New-Object Windows.Automation.PropertyCondition $A::ControlTypeProperty, $_ }))
    $same = New-Object Windows.Automation.AndCondition ([Windows.Automation.Condition[]]@((New-Object Windows.Automation.PropertyCondition $A::NameProperty, $name), $links))
    $hit = $root.FindFirst([Windows.Automation.TreeScope]::Descendants, $same)
    if (-not $hit) { return @{ ok = $false } }
    $p = $null
    if ($hit.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern, [ref]$p)) { $p.Invoke() }
    elseif ($hit.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern, [ref]$p)) { $p.Select() }
    else { return @{ ok = $false } }
    @{ ok = $true }
}
function Go-Back($window) {
    $root = $A::FromHandle([IntPtr][long]$window)
    if (-not (Test-Site $root)) { return @{ ok = $false } }
    $same = New-Object Windows.Automation.AndCondition ([Windows.Automation.Condition[]]@((New-Object Windows.Automation.PropertyCondition $A::NameProperty, 'Back'), (New-Object Windows.Automation.PropertyCondition $A::ControlTypeProperty, $T::Button)))
    $hit = $root.FindFirst([Windows.Automation.TreeScope]::Descendants, $same)  # the browser's own bar comes before the page
    $p = $null
    if (-not $hit -or -not $hit.Current.IsEnabled -or -not $hit.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern, [ref]$p)) { return @{ ok = $false } }
    $p.Invoke(); @{ ok = $true }
}
function Move-Page($window, $to) {
    $can = New-Object Windows.Automation.AndCondition ([Windows.Automation.Condition[]]@((New-Object Windows.Automation.PropertyCondition $A::IsScrollPatternAvailableProperty, $true), (New-Object Windows.Automation.PropertyCondition ([Windows.Automation.ScrollPattern]::VerticallyScrollableProperty), $true)))
    $best = $null; $size = 0
    foreach ($e in $A::FromHandle([IntPtr][long]$window).FindAll([Windows.Automation.TreeScope]::Subtree, $can)) {
        $r = $e.Current.BoundingRectangle
        if (-not $r.IsEmpty -and $r.Width * $r.Height -gt $size) { $best = $e; $size = $r.Width * $r.Height }
    }
    if (-not $best) { return @{ ok = $false } }
    $p = $best.GetCurrentPattern([Windows.Automation.ScrollPattern]::Pattern); $keep = [Windows.Automation.ScrollPattern]::NoScroll
    $before = $p.Current.VerticalScrollPercent
    switch ($to) {
        'top' { $p.SetScrollPercent($keep, 0); return @{ ok = $true; moved = ($before -gt 0.1) } }
        'bottom' { $p.SetScrollPercent($keep, 100); return @{ ok = $true; moved = ($before -lt 99.9) } }
        default {
            # In small steps, so the page glides instead of jumping.
            $far = if ($p.Current.VerticalViewSize -ge 100) { 0 } else { 80 * $p.Current.VerticalViewSize / (100 - $p.Current.VerticalViewSize) }
            if ($to -eq 'up') { $far = -$far }
            foreach ($i in 1..12) { $k = $i / 12; $p.SetScrollPercent($keep, [Math]::Max(0, [Math]::Min(100, $before + $far * $k * $k * (3 - 2 * $k)))); Start-Sleep -Milliseconds 16 }
        }
    }
    @{ ok = $true; moved = ([Math]::Abs($p.Current.VerticalScrollPercent - $before) -gt 0.1) }
}

$link = New-Object Net.Sockets.TcpClient '127.0.0.1', ([int]$env:JARVIS_PORT)
$utf8 = New-Object Text.UTF8Encoding $false
$reader = New-Object IO.StreamReader $link.GetStream(), $utf8
$writer = New-Object IO.StreamWriter $link.GetStream(), $utf8; $writer.AutoFlush = $true
$writer.WriteLine($env:JARVIS_KEY); $writer.WriteLine('ready')
while ($null -ne ($line = $reader.ReadLine())) {
    try { $m = $line | ConvertFrom-Json; $answer = switch ($m.do) { 'open' { Open-Named $m.window $m.name } 'back' { Go-Back $m.window } 'scroll' { Move-Page $m.window $m.to } 'page' { Get-Page $m.window } default { Get-Controls $m.window } } } catch { $answer = @{ error = "$_" } }
    $writer.WriteLine((ConvertTo-Json -Compress -Depth 4 -InputObject $answer))
}
