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
    if (-not [Windows.SystemParameters]::ClientAreaAnimation) { $ms = 1 }  # animations are turned off in Windows Settings
    $a.Duration = New-Object Windows.Duration ([TimeSpan]::FromMilliseconds($ms))
    if ($ease) { $e = New-Object Windows.Media.Animation.QuinticEase; $e.EasingMode = 'EaseOut'; $a.EasingFunction = $e }  # quick to start, soft to stop
    [Windows.Media.Animation.Timeline]::SetDesiredFrameRate($a, 60)
    $a
}

# The glow: four thin strips, so Windows redraws a few pixels and not the whole screen.
$edge = 34
$stops = "<GradientStop Color='#3CD6B4' Offset='0'/><GradientStop Color='#58A6FF' Offset='.5'/><GradientStop Color='#3CD6B4' Offset='1'/>"  # the same from both ends
function New-Strip($x, $y, $w, $h, $flat, $fade) {
    $end = if ($flat) { '1,0' } else { '0,1' }
    New-Layer $x $y $w $h "<Grid x:Name='glow' Opacity='0'><Grid.OpacityMask><LinearGradientBrush StartPoint='$($fade[0])' EndPoint='$($fade[1])'><GradientStop Color='#FF000000' Offset='0'/><GradientStop Color='#70000000' Offset='.18'/><GradientStop Color='#1C000000' Offset='.55'/><GradientStop Color='#00000000' Offset='1'/></LinearGradientBrush></Grid.OpacityMask><Rectangle x:Name='paint'><Rectangle.Fill><LinearGradientBrush StartPoint='0,0' EndPoint='$end'>$stops</LinearGradientBrush></Rectangle.Fill></Rectangle></Grid>"
}
$strips = @(
    (New-Strip 0 0 $fullW $edge $true @('0,0', '0,1')), (New-Strip 0 ($fullH - $edge) $fullW $edge $true @('0,1', '0,0')),
    (New-Strip 0 0 $edge $fullH $false @('0,0', '1,0')), (New-Strip ($fullW - $edge) 0 $edge $fullH $false @('1,0', '0,0'))
)

# The orb, its one-line label and the reply, at the top centre.
$top = New-Layer (($fullW - 680) / 2) 0 680 260 @"
<StackPanel HorizontalAlignment='Center'>
  <Grid x:Name='orb' Width='22' Height='22' Margin='0,8,0,0' Opacity='.5'>
    <Ellipse><Ellipse.Fill><RadialGradientBrush GradientOrigin='.35,.3'><GradientStop Color='#E9FFF8' Offset='0'/><GradientStop x:Name='core' Color='#3CD6B4' Offset='.45'/><GradientStop Color='#1F5F78' Offset='1'/></RadialGradientBrush></Ellipse.Fill></Ellipse>
  </Grid>
  <Border x:Name='pill' Opacity='0' Margin='0,4,0,0' CornerRadius='13' Background='#F01C1C1E' BorderBrush='#2EFFFFFF' BorderThickness='1' Padding='13,4' HorizontalAlignment='Center'><TextBlock x:Name='label' FontFamily='Segoe UI Variable Text, Segoe UI' FontSize='13' FontWeight='SemiBold' Foreground='#F5F5F7'/></Border>
  <Border x:Name='bubble' Opacity='0' Margin='0,8,0,0' CornerRadius='22' Background='#F01C1C1E' BorderBrush='#2EFFFFFF' BorderThickness='1' Padding='20,12' HorizontalAlignment='Center' MaxWidth='620'><TextBlock x:Name='reply' TextWrapping='Wrap' FontFamily='Segoe UI Variable Text, Segoe UI' FontSize='16' LineHeight='23' Foreground='#F5F5F7'/></Border>
</StackPanel>
"@
# The checklist, at the top right.
$side = New-Layer ($fullW - 316) 84 300 420 @"
<Border x:Name='card' Opacity='0' VerticalAlignment='Top' CornerRadius='22' Background='#F01C1C1E' BorderBrush='#2EFFFFFF' BorderThickness='1' Padding='18,14'>
  <StackPanel><TextBlock x:Name='title' FontFamily='Segoe UI Variable Text, Segoe UI' FontSize='13' FontWeight='SemiBold' Foreground='#A1A1A6' Margin='0,0,0,8' TextTrimming='CharacterEllipsis'/><StackPanel x:Name='rows'/></StackPanel>
</Border>
"@
$card = $side.FindName('card'); $title = $side.FindName('title'); $rows = $side.FindName('rows')
function Set-List($list) {
    $title.Text = $list.title
    $rows.Children.Clear()
    foreach ($i in $list.items) {
        $colour, $sign = switch ($i[1]) {
            'done' { '#A1A1A6', "<Ellipse Fill='#3CD6B4'/><Path Data='M4.6,8.4 L7,10.8 L11.4,5.6' Stroke='#10201B' StrokeThickness='1.7' StrokeStartLineCap='Round' StrokeEndLineCap='Round' StrokeLineJoin='Round'/>" }
            'now' { '#F5F5F7', "<Ellipse Stroke='#F5F5F7' StrokeThickness='1.6'/><Ellipse Fill='#F5F5F7' Margin='4.5'/>" }
            default { '#D1D1D6', "<Ellipse Stroke='#7C7C80' StrokeThickness='1.6'/>" }
        }
        $t = [Windows.Markup.XamlReader]::Parse("<DockPanel $ns Height='28'><Grid Width='16' Height='16' Margin='0,0,10,0' VerticalAlignment='Center'>$sign</Grid><TextBlock VerticalAlignment='Center' FontFamily='Segoe UI Variable Text, Segoe UI' FontSize='14.5' Foreground='$colour' TextTrimming='CharacterEllipsis'/></DockPanel>")
        $t.Children[1].Text = "$($i[0])"  # other people's words are set as text, never read as markup
        if ($i[1] -eq 'now') { $t.Children[1].FontWeight = 'SemiBold' }
        [void]$rows.Children.Add($t)
    }
    Set-Fade $card 1
}
# The box around the thing Jarvis is talking about.
$ink = New-Layer 0 0 $fullW $fullH @"
<Canvas>
  <Border x:Name='box' Opacity='0' CornerRadius='12' BorderThickness='2.5' BorderBrush='#3CD6B4' Background='#263CD6B4' SnapsToDevicePixels='True'/>
</Canvas>
"@
$orb = $top.FindName('orb'); $core = $top.FindName('core')
$pill = $top.FindName('pill'); $label = $top.FindName('label'); $bubble = $top.FindName('bubble'); $reply = $top.FindName('reply')
$box = $ink.FindName('box')
$fadeP = [Windows.UIElement]::OpacityProperty
$script:boxed = $false

function Set-Fade($what, $to, $ms = 250) { $what.BeginAnimation($fadeP, (New-Animation $null $to $ms)) }
function Set-State($name, $text) {
    $colour = @{ listening = '#3CD6B4'; thinking = '#A07CFF'; talking = '#FF9A62'; ready = '#3CD6B4'; paused = '#9A9A9A' }[$name]
    if ($script:guiding -and $name -ne 'paused') { $colour = $script:modeColour }
    $core.Color = [Windows.Media.ColorConverter]::ConvertFromString($colour)
    $awake = $name -in 'listening', 'thinking', 'talking'
    Set-Fade $orb $(if ($awake) { 1 } else { .5 })
    if ($text) { $label.Text = $text; Set-Fade $pill 1 } else { Set-Fade $pill 0 }
    foreach ($s in $strips) { Set-Fade $s.FindName('glow') $(if ($awake) { 1 } else { 0 }) 400 }
}
# Showing someone around looks different from answering: amber, with its label always in view. Working for them is violet.
$guideColour = '#F2B84B'; $doingColour = '#B58CFF'; $script:modeColour = $guideColour; $script:guiding = $false
function Set-Guiding($on) {
    $script:guiding = [bool]$on
    $doing = "$on" -eq 'doing'; $script:modeColour = if ($doing) { $doingColour } else { $guideColour }
    $c = if ($on) { $script:modeColour } else { '#3CD6B4' }
    $brush = New-Object Windows.Media.BrushConverter
    $box.BorderBrush = $brush.ConvertFromString($c); $box.Background = $brush.ConvertFromString('#26' + $c.Substring(1))
    $pill.BorderBrush = $brush.ConvertFromString($(if ($on) { $c } else { '#2EFFFFFF' }))
    $edges = if ($doing) { $doingColour, '#E0CCFF', $doingColour } elseif ($on) { $guideColour, '#FFDC94', $guideColour } else { '#3CD6B4', '#58A6FF', '#3CD6B4' }
    foreach ($s in $strips) {
        foreach ($i in 0..2) { $s.FindName('paint').Fill.GradientStops[$i].Color = [Windows.Media.ColorConverter]::ConvertFromString($edges[$i]) }
    }
}
function Set-Mark($m) {
    # The same space on every side. A new box fades in where it belongs; an open one glides to the next place.
    $pad = 8
    $to = @(($m.x * $fullW - $pad), ($m.y * $fullH - $pad), ($m.w * $fullW + 2 * $pad), ($m.h * $fullH + 2 * $pad))
    $parts = [Windows.Controls.Canvas]::LeftProperty, [Windows.Controls.Canvas]::TopProperty, [Windows.FrameworkElement]::WidthProperty, [Windows.FrameworkElement]::HeightProperty
    foreach ($i in 0..3) {
        if ($script:boxed) { $box.BeginAnimation($parts[$i], (New-Animation $null $to[$i] 480)) }
        else { $box.BeginAnimation($parts[$i], $null); $box.SetValue($parts[$i], [double]$to[$i]) }
    }
    $script:boxed = $true
    Set-Fade $box 1 220
}
# Several labelled boxes at once. They appear one after another, so the eye can follow.
$sheet = $box.Parent; $script:tagged = @()
function Clear-Tags { foreach ($t in $script:tagged) { $sheet.Children.Remove($t) }; $script:tagged = @() }
function Set-Marks($marks) {
    $fresh = $script:tagged.Count -eq 0
    Clear-Tags; $script:boxed = $false; Set-Fade $box 0 120
    $brush = New-Object Windows.Media.BrushConverter; $wait = 0
    foreach ($m in $marks) {
        $b = New-Object Windows.Controls.Border
        $b.CornerRadius = New-Object Windows.CornerRadius 12; $b.BorderThickness = New-Object Windows.Thickness 2.5
        $b.BorderBrush = $brush.ConvertFromString('#3CD6B4'); $b.Background = $brush.ConvertFromString('#1A3CD6B4')
        $b.Width = $m.w * $fullW + 16; $b.Height = $m.h * $fullH + 16
        [Windows.Controls.Canvas]::SetLeft($b, $m.x * $fullW - 8); [Windows.Controls.Canvas]::SetTop($b, $m.y * $fullH - 8)
        $t = New-Object Windows.Controls.TextBlock
        $t.Text = $m.name; $t.FontSize = 13; $t.FontWeight = 'SemiBold'; $t.Foreground = $brush.ConvertFromString('#10201B')
        $t.FontFamily = New-Object Windows.Media.FontFamily 'Segoe UI Variable Text, Segoe UI'
        $tag = New-Object Windows.Controls.Border
        $tag.Child = $t; $tag.CornerRadius = New-Object Windows.CornerRadius 11; $tag.Background = $brush.ConvertFromString('#3CD6B4')
        $tag.Padding = New-Object Windows.Thickness 10, 2, 10, 3
        # The tag sits to the right of its box, where it hides no words, or at the end inside it when there is no room.
        $tag.Measure((New-Object Windows.Size 400, 60)); $right = $m.x * $fullW + $m.w * $fullW + 16
        if ($right + $tag.DesiredSize.Width -gt $fullW - 8) { $right = $fullW - $tag.DesiredSize.Width - 8 }
        [Windows.Controls.Canvas]::SetLeft($tag, $right); [Windows.Controls.Canvas]::SetTop($tag, ($m.y + $m.h / 2) * $fullH - $tag.DesiredSize.Height / 2)
        foreach ($e in $b, $tag) {
            [void]$sheet.Children.Add($e); $script:tagged += $e
            if ($fresh) { $e.Opacity = 0; $a = New-Animation 0 1 260; $a.BeginTime = [TimeSpan]::FromMilliseconds($wait); $e.BeginAnimation($fadeP, $a) }
        }
        $wait += 220
    }
}
function Clear-Mark { $script:boxed = $false; Set-Fade $box 0 220; Clear-Tags }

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
            if ($null -ne $m.guiding) { Set-Guiding $m.guiding }
            if ($m.state) { Set-State $m.state $m.label }
            if ($null -ne $m.reply) { if ($m.reply) { $reply.Text = $m.reply; Set-Fade $bubble 1 150 } else { Set-Fade $bubble 0 } }
            if ($m.mark) { Clear-Tags; Set-Mark $m.mark }
            if ($m.list) { Set-List $m.list }
            if ($m.unlist) { Set-Fade $card 0 }
            if ($m.font) { $reply.FontSize = $m.font; $reply.LineHeight = $m.font * 1.45 }
            if ($m.unmark) { Clear-Mark }
            if ($m.marks) { Set-Marks $m.marks }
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
