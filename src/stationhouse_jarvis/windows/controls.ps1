# Lists the buttons, links and tabs of the window in front, with their exact places, as Windows gives them to screen readers.
# It only looks. What someone typed into a box is never read, except the address bar of a browser.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, WindowsBase
$A = [Windows.Automation.AutomationElement]; $T = [Windows.Automation.ControlType]
$kinds = $T::Button, $T::Hyperlink, $T::TabItem, $T::MenuItem, $T::CheckBox, $T::RadioButton, $T::ComboBox, $T::Edit
$any = New-Object Windows.Automation.OrCondition ([Windows.Automation.Condition[]]@($kinds | ForEach-Object { New-Object Windows.Automation.PropertyCondition $A::ControlTypeProperty, $_ }))
$wanted = New-Object Windows.Automation.AndCondition ([Windows.Automation.Condition[]]@((New-Object Windows.Automation.PropertyCondition $A::IsOffscreenProperty, $false), $any))
$fetch = New-Object Windows.Automation.CacheRequest
foreach ($p in $A::NameProperty, $A::BoundingRectangleProperty, $A::ControlTypeProperty) { $fetch.Add($p) }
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

$link = New-Object Net.Sockets.TcpClient '127.0.0.1', ([int]$env:JARVIS_PORT)
$utf8 = New-Object Text.UTF8Encoding $false
$reader = New-Object IO.StreamReader $link.GetStream(), $utf8
$writer = New-Object IO.StreamWriter $link.GetStream(), $utf8; $writer.AutoFlush = $true
$writer.WriteLine($env:JARVIS_KEY); $writer.WriteLine('ready')
while ($null -ne ($line = $reader.ReadLine())) {
    try { $m = $line | ConvertFrom-Json; $answer = Get-Controls $m.window } catch { $answer = @{ error = "$_" } }
    $writer.WriteLine((ConvertTo-Json -Compress -Depth 4 -InputObject $answer))
}
