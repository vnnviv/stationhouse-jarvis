# Draws Jarvis on top of the screen. It has no buttons and takes no clicks: it only shows what companion.py sends.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase
$fullW = [Windows.SystemParameters]::PrimaryScreenWidth
$fullH = [Windows.SystemParameters]::PrimaryScreenHeight
$ns = 'xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"'
function New-Layer($x, $y, $w, $h, $body) {
    $xaml = "<Window $ns Title='Jarvis overlay' WindowStyle='None' AllowsTransparency='True' Background='{x:Null}' Topmost='True' ShowInTaskbar='False' ShowActivated='False' Focusable='False' IsHitTestVisible='False' ResizeMode='NoResize' WindowStartupLocation='Manual' Left='$x' Top='$y' Width='$w' Height='$h'>$body</Window>"
    [Windows.Markup.XamlReader]::Parse($xaml)
}
function New-Animation($from, $to, $ms, $ease = $true) {
    $a = New-Object Windows.Media.Animation.DoubleAnimation
    if ($null -ne $from) { $a.From = $from }
    $a.To = $to
    $a.Duration = New-Object Windows.Duration ([TimeSpan]::FromMilliseconds($ms))
    if ($ease) { $e = New-Object Windows.Media.Animation.CubicEase; $e.EasingMode = 'EaseInOut'; $a.EasingFunction = $e }
    [Windows.Media.Animation.Timeline]::SetDesiredFrameRate($a, 30)
    $a
}

# The glow: four thin strips, so Windows redraws a few pixels and not the whole screen.
$edge = 34
$stops = "<GradientStop Color='#3CD6B4' Offset='0'/><GradientStop Color='#58A6FF' Offset='.25'/><GradientStop Color='#A07CFF' Offset='.5'/><GradientStop Color='#FF9A62' Offset='.75'/><GradientStop Color='#3CD6B4' Offset='1'/>"
function New-Strip($x, $y, $w, $h, $flat, $fade) {
    $end = if ($flat) { '1,0' } else { '0,1' }
    New-Layer $x $y $w $h "<Grid x:Name='glow' Opacity='0'><Grid.OpacityMask><LinearGradientBrush StartPoint='$($fade[0])' EndPoint='$($fade[1])'><GradientStop Color='#FF000000' Offset='0'/><GradientStop Color='#70000000' Offset='.18'/><GradientStop Color='#1C000000' Offset='.55'/><GradientStop Color='#00000000' Offset='1'/></LinearGradientBrush></Grid.OpacityMask><Rectangle><Rectangle.Fill><LinearGradientBrush x:Name='brush' StartPoint='0,0' EndPoint='$end' SpreadMethod='Repeat'>$stops</LinearGradientBrush></Rectangle.Fill></Rectangle></Grid>"
}
$strips = @(
    (New-Strip 0 0 $fullW $edge $true @('0,0', '0,1')), (New-Strip 0 ($fullH - $edge) $fullW $edge $true @('0,1', '0,0')),
    (New-Strip 0 0 $edge $fullH $false @('0,0', '1,0')), (New-Strip ($fullW - $edge) 0 $edge $fullH $false @('1,0', '0,0'))
)
$slides = @(foreach ($i in 0..3) {
    $t = New-Object Windows.Media.TranslateTransform; $strips[$i].FindName('brush').RelativeTransform = $t
    @{ Move = $t; Along = $(if ($i -lt 2) { [Windows.Media.TranslateTransform]::XProperty } else { [Windows.Media.TranslateTransform]::YProperty }) }
})

# The orb, its one-line label and the reply, at the top centre.
$top = New-Layer (($fullW - 680) / 2) 0 680 260 @"
<StackPanel HorizontalAlignment='Center'>
  <Grid x:Name='orb' Width='30' Height='30' Margin='0,7,0,0' Opacity='.55' RenderTransformOrigin='.5,.5'>
    <Grid.RenderTransform><ScaleTransform x:Name='size' ScaleX='.5' ScaleY='.5'/></Grid.RenderTransform>
    <Ellipse Fill='#30FFFFFF' Stroke='#60FFFFFF' StrokeThickness='1'/>
    <Ellipse Margin='4'><Ellipse.Fill><RadialGradientBrush GradientOrigin='.35,.3'><GradientStop Color='#E9FFF8' Offset='0'/><GradientStop x:Name='core' Color='#3CD6B4' Offset='.45'/><GradientStop Color='#1F5F78' Offset='1'/></RadialGradientBrush></Ellipse.Fill></Ellipse>
  </Grid>
  <Border x:Name='pill' Opacity='0' Margin='0,3,0,0' CornerRadius='12' Background='#E6F7F5F0' BorderBrush='#30000000' BorderThickness='1' Padding='12,3' HorizontalAlignment='Center'><TextBlock x:Name='label' FontFamily='Segoe UI Variable Text, Segoe UI' FontSize='13' FontWeight='SemiBold' Foreground='#1D2420'/></Border>
  <Border x:Name='bubble' Opacity='0' Margin='0,8,0,0' CornerRadius='18' Background='#EE15191A' Padding='18,10' HorizontalAlignment='Center' MaxWidth='620'><TextBlock x:Name='reply' TextWrapping='Wrap' FontFamily='Segoe UI Variable Text, Segoe UI' FontSize='16' LineHeight='23' Foreground='White'/></Border>
</StackPanel>
"@
# The checklist, at the top right.
$side = New-Layer ($fullW - 316) 84 300 420 @"
<Border x:Name='card' Opacity='0' VerticalAlignment='Top' CornerRadius='16' Background='#EE15191A' Padding='16,12'>
  <StackPanel><TextBlock x:Name='title' FontFamily='Segoe UI Variable Text, Segoe UI' FontSize='13' FontWeight='SemiBold' Foreground='#9FE8D3' Margin='0,0,0,6' TextTrimming='CharacterEllipsis'/><StackPanel x:Name='rows'/></StackPanel>
</Border>
"@
$card = $side.FindName('card'); $title = $side.FindName('title'); $rows = $side.FindName('rows')
function Set-List($list) {
    $title.Text = $list.title
    $rows.Children.Clear()
    foreach ($i in $list.items) {
        $t = New-Object Windows.Controls.TextBlock
        $t.Height = 25; $t.FontSize = 14.5; $t.TextTrimming = 'CharacterEllipsis'
        $t.FontFamily = New-Object Windows.Media.FontFamily 'Segoe UI Variable Text, Segoe UI'
        $sign, $colour = switch ($i[1]) { 'done' { [char]0x2713, '#8FD9B6' } 'now' { [char]0x25CF, '#FFFFFF' } default { [char]0x25CB, '#A9B2AF' } }
        $t.Text = "$sign  $($i[0])"
        $t.Foreground = New-Object Windows.Media.SolidColorBrush ([Windows.Media.ColorConverter]::ConvertFromString($colour))
        if ($i[1] -eq 'now') { $t.FontWeight = 'SemiBold' }
        [void]$rows.Children.Add($t)
    }
    Set-Fade $card 1
}
# The circle drawn around something on the screen, and Jarvis's own pointer.
$ink = New-Layer 0 0 $fullW $fullH @"
<Canvas>
  <Path x:Name='ring' Opacity='0' Stroke='#3CD6B4' StrokeThickness='4' StrokeStartLineCap='Round' StrokeEndLineCap='Round' StrokeLineJoin='Round'><Path.Effect><DropShadowEffect Color='#3CD6B4' BlurRadius='16' ShadowDepth='0' Opacity='.8' RenderingBias='Performance'/></Path.Effect></Path>
  <Path x:Name='pointer' Opacity='0' Data='M0,0 L0,21 L5.2,16.4 L8.6,24 L12.4,22.3 L9.1,14.9 L16,14.4 Z' Fill='#111' Stroke='White' StrokeThickness='1.8' StrokeLineJoin='Round'><Path.RenderTransform><ScaleTransform ScaleX='1.25' ScaleY='1.25'/></Path.RenderTransform></Path>
</Canvas>
"@
$orb = $top.FindName('orb'); $size = $top.FindName('size'); $core = $top.FindName('core')
$pill = $top.FindName('pill'); $label = $top.FindName('label'); $bubble = $top.FindName('bubble'); $reply = $top.FindName('reply')
$ring = $ink.FindName('ring'); $pointer = $ink.FindName('pointer')
$fadeP = [Windows.UIElement]::OpacityProperty
$script:at = @(($fullW / 2), 40)
$script:awake = $false

function Set-Fade($what, $to, $ms = 250) { $what.BeginAnimation($fadeP, (New-Animation $null $to $ms)) }
function Set-State($name, $text) {
    $colour = @{ listening = '#3CD6B4'; thinking = '#A07CFF'; talking = '#FF9A62'; ready = '#3CD6B4'; paused = '#9A9A9A' }[$name]
    $core.Color = [Windows.Media.ColorConverter]::ConvertFromString($colour)
    $awake = $name -in 'listening', 'thinking', 'talking'
    Set-Fade $orb $(if ($awake) { 1 } else { .55 })
    $scale = if ($awake) { 1 } else { .5 }
    foreach ($p in [Windows.Media.ScaleTransform]::ScaleXProperty, [Windows.Media.ScaleTransform]::ScaleYProperty) { $size.BeginAnimation($p, (New-Animation $null $scale 250)) }
    if ($text) { $label.Text = $text; Set-Fade $pill 1 } else { Set-Fade $pill 0 }
    foreach ($s in $strips) { Set-Fade $s.FindName('glow') $(if ($awake) { 1 } else { 0 }) 400 }
    if ($awake -ne $script:awake) {
        foreach ($s in $slides) {
            if ($awake) { $a = New-Animation 0 1 6000 $false; $a.RepeatBehavior = [Windows.Media.Animation.RepeatBehavior]::Forever; $s.Move.BeginAnimation($s.Along, $a) }
            else { $s.Move.BeginAnimation($s.Along, $null) }
        }
        $script:awake = $awake
    }
}
function Set-Mark($m) {
    $pad = 9; $x = $m.x * $fullW - $pad; $y = $m.y * $fullH - $pad; $w = $m.w * $fullW + 2 * $pad; $h = $m.h * $fullH + 2 * $pad
    # A loop that overshoots its start, so it looks drawn by hand and not like a selected box.
    $n = [Globalization.CultureInfo]::InvariantCulture
    $f = { param($fx, $fy) ($x + $w * $fx).ToString('0.0', $n) + ',' + ($y + $h * $fy).ToString('0.0', $n) }
    $ring.Data = [Windows.Media.Geometry]::Parse("M$(& $f .06 .2) C$(& $f .3 -.12) $(& $f .85 -.1) $(& $f 1 .3) C$(& $f 1.06 .85) $(& $f .8 1.08) $(& $f .45 1.04) C$(& $f .1 1.06) $(& $f -.05 .85) $(& $f 0 .45) C$(& $f .03 .1) $(& $f .15 -.02) $(& $f .3 -.06)")
    $long = (2 * ($w + $h)) / 4 + 20
    $ring.StrokeDashArray = New-Object Windows.Media.DoubleCollection (, [double[]]@($long, $long))
    $ring.BeginAnimation([Windows.Shapes.Shape]::StrokeDashOffsetProperty, (New-Animation $long 0 700))
    Set-Fade $ring 1 120
    $to = @([Math]::Min($x + $w - 4, $fullW - 30), [Math]::Min($y + $h - 6, $fullH - 40))
    $pointer.BeginAnimation([Windows.Controls.Canvas]::LeftProperty, (New-Animation $script:at[0] $to[0] 450))
    $pointer.BeginAnimation([Windows.Controls.Canvas]::TopProperty, (New-Animation $script:at[1] $to[1] 450))
    Set-Fade $pointer 1 120
    $script:at = $to
}

$link = New-Object Net.Sockets.TcpClient '127.0.0.1', ([int]$env:JARVIS_PORT)
$reader = New-Object IO.StreamReader $link.GetStream(), ([Text.Encoding]::UTF8)
$writer = New-Object IO.StreamWriter $link.GetStream(); $writer.AutoFlush = $true
$writer.WriteLine($env:JARVIS_KEY)
$layers = @($strips) + @($side, $ink, $top)
foreach ($l in $layers) { $l.Show() }
$writer.WriteLine('ready')
$script:next = $reader.ReadLineAsync()
$timer = New-Object Windows.Threading.DispatcherTimer
$timer.Interval = [TimeSpan]::FromMilliseconds(25)
$timer.Add_Tick({
    try {
        while ($script:next.IsCompleted) {
            $line = $script:next.Result
            if ($null -eq $line) { $timer.Stop(); [Windows.Threading.Dispatcher]::CurrentDispatcher.InvokeShutdown(); return }
            $script:next = $reader.ReadLineAsync()
            $m = $line | ConvertFrom-Json
            if ($m.state) { Set-State $m.state $m.label }
            if ($null -ne $m.reply) { if ($m.reply) { $reply.Text = $m.reply; Set-Fade $bubble 1 150 } else { Set-Fade $bubble 0 } }
            if ($m.mark) { Set-Mark $m.mark }
            if ($m.list) { Set-List $m.list }
            if ($m.unlist) { Set-Fade $card 0 }
            if ($m.font) { $reply.FontSize = $m.font; $reply.LineHeight = $m.font * 1.45 }
            if ($m.unmark) { Set-Fade $ring 0 200; Set-Fade $pointer 0 200 }
            if ($m.save) {  # for checking the drawing without photographing the person's screen
                $r = New-Object Windows.Media.Imaging.RenderTargetBitmap ([int]$fullW), ([int]$fullH), 96, 96, ([Windows.Media.PixelFormats]::Pbgra32)
                foreach ($l in $layers) { $v = New-Object Windows.Media.DrawingVisual; $d = $v.RenderOpen(); $b = New-Object Windows.Media.VisualBrush $l.Content; $b.Stretch = 'None'; $b.AlignmentX = 'Left'; $b.AlignmentY = 'Top'; $b.ViewboxUnits = 'Absolute'; $b.Viewbox = New-Object Windows.Rect 0, 0, $l.Width, $l.Height; $d.DrawRectangle($b, $null, (New-Object Windows.Rect $l.Left, $l.Top, $l.Width, $l.Height)); $d.Close(); $r.Render($v) }
                $e = New-Object Windows.Media.Imaging.PngBitmapEncoder; $e.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($r)); $o = [IO.File]::Create($m.save); $e.Save($o); $o.Close()
            }
        }
    } catch { [Console]::Error.WriteLine("overlay: $_") }
})
$timer.Start()
[Windows.Threading.Dispatcher]::Run()
