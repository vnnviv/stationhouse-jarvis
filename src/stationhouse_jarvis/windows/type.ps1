# A slim bar for typing to Jarvis, for quiet places. It opens on a key press, and closes on Enter, Esc or a click elsewhere.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase
$xaml = @"
<Window xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml'
        Title='Type to Jarvis' WindowStyle='None' AllowsTransparency='True' Background='Transparent' Topmost='True' ShowInTaskbar='False'
        ResizeMode='NoResize' Width='600' Height='64' WindowStartupLocation='Manual' Opacity='0'>
  <Border Margin='8' CornerRadius='24' Background='#F215191A' BorderBrush='#3CD6B4' BorderThickness='1.5' Padding='20,0'>
    <Grid>
      <TextBlock x:Name='hint' Text='Ask me anything, then press Enter' VerticalAlignment='Center' FontFamily='Segoe UI Variable Text, Segoe UI' FontSize='16' Foreground='#8FA39C'/>
      <TextBox x:Name='text' VerticalAlignment='Center' MaxLength='800' Background='Transparent' BorderThickness='0' Padding='0' FontFamily='Segoe UI Variable Text, Segoe UI' FontSize='16' Foreground='White' CaretBrush='#3CD6B4'/>
    </Grid>
  </Border>
</Window>
"@
function Read-Typed {
    $w = [Windows.Markup.XamlReader]::Parse($xaml)
    $text = $w.FindName('text'); $hint = $w.FindName('hint'); $script:typed = ''; $script:closing = $false
    $w.Left = ([Windows.SystemParameters]::PrimaryScreenWidth - $w.Width) / 2; $w.Top = 64
    $text.Add_TextChanged({ $hint.Visibility = if ($text.Text) { 'Hidden' } else { 'Visible' } })
    $w.Add_PreviewKeyDown({
        if ($_.Key -eq 'Return') { $script:typed = $text.Text; $script:closing = $true; $w.Close() }
        elseif ($_.Key -eq 'Escape') { $script:closing = $true; $w.Close() }
    })
    $w.Add_Deactivated({ if (-not $script:closing) { $script:closing = $true; $w.Close() } })
    $w.Add_ContentRendered({
        $null = $w.Activate(); $null = $text.Focus()
        $a = New-Object Windows.Media.Animation.DoubleAnimation 0, 1, (New-Object Windows.Duration ([TimeSpan]::FromMilliseconds(160)))
        $w.BeginAnimation([Windows.UIElement]::OpacityProperty, $a)
    })
    $null = $w.ShowDialog()
    @{ text = "$script:typed" }
}

$link = New-Object Net.Sockets.TcpClient '127.0.0.1', ([int]$env:JARVIS_PORT)
$utf8 = New-Object Text.UTF8Encoding $false
$reader = New-Object IO.StreamReader $link.GetStream(), $utf8
$writer = New-Object IO.StreamWriter $link.GetStream(), $utf8; $writer.AutoFlush = $true
$writer.WriteLine($env:JARVIS_KEY); $writer.WriteLine('ready')
while ($null -ne ($line = $reader.ReadLine())) {
    try { $answer = Read-Typed } catch { $answer = @{ error = "$_" } }
    $writer.WriteLine((ConvertTo-Json -Compress -InputObject $answer))
}
