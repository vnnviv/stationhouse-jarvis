# A slim bar for typing to Jarvis, for quiet places. It opens on a key press, and closes on Enter, Esc or a click elsewhere.
# Also the card that asks before Jarvis does something that is hard to undo. Only the person's own press on it counts as a yes.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase
$xaml = @"
<Window xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml'
        Title='Type to Jarvis' WindowStyle='None' AllowsTransparency='True' Background='Transparent' Topmost='True' ShowInTaskbar='False'
        ResizeMode='NoResize' Width='696' Height='112' WindowStartupLocation='Manual' Opacity='0'>
  <Grid Margin='28'>
    <Border CornerRadius='28' Background='#F61C1C1E'><Border.Effect><DropShadowEffect BlurRadius='26' ShadowDepth='6' Direction='270' Opacity='.42'/></Border.Effect></Border>  <!-- apart from the words, which a shadow would blur -->
    <Border CornerRadius='28' BorderBrush='#33FFFFFF' BorderThickness='1' Padding='18,0,24,0'>
      <DockPanel>
        <Ellipse Width='20' Height='20' Margin='0,0,14,0' VerticalAlignment='Center'><Ellipse.Fill><RadialGradientBrush GradientOrigin='.35,.3'><GradientStop Color='#E9FFF8' Offset='0'/><GradientStop Color='#3CD6B4' Offset='.45'/><GradientStop Color='#1F5F78' Offset='1'/></RadialGradientBrush></Ellipse.Fill></Ellipse>
        <Grid>
          <TextBlock x:Name='hint' Text='Ask me anything, then press Enter' VerticalAlignment='Center' FontFamily='Segoe UI Variable Display, Segoe UI' FontSize='20' Foreground='#98989D'/>
          <TextBox x:Name='text' VerticalAlignment='Center' MaxLength='800' Background='Transparent' BorderThickness='0' Padding='0' FontFamily='Segoe UI Variable Display, Segoe UI' FontSize='20' Foreground='#F5F5F7' CaretBrush='#3CD6B4'/>
        </Grid>
      </DockPanel>
    </Border>
  </Grid>
</Window>
"@
function Read-Typed {
    $w = [Windows.Markup.XamlReader]::Parse($xaml)
    $text = $w.FindName('text'); $hint = $w.FindName('hint'); $script:typed = ''; $script:closing = $false
    $w.Left = ([Windows.SystemParameters]::PrimaryScreenWidth - $w.Width) / 2; $w.Top = 44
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

$card = @"
<Window xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml'
        Title='Jarvis is asking' WindowStyle='None' AllowsTransparency='True' Background='Transparent' Topmost='True' ShowInTaskbar='False'
        ResizeMode='NoResize' Width='496' SizeToContent='Height' WindowStartupLocation='Manual' Opacity='0'>
  <Window.Resources>
    <Style TargetType='Button'>
      <Setter Property='FontFamily' Value='Segoe UI Variable Text, Segoe UI'/><Setter Property='FontSize' Value='15'/><Setter Property='Cursor' Value='Hand'/>
      <Setter Property='Template'><Setter.Value><ControlTemplate TargetType='Button'>
        <Border x:Name='b' CornerRadius='20' Background='{TemplateBinding Background}' BorderBrush='{TemplateBinding BorderBrush}' BorderThickness='2' Padding='20,9'>
          <ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/></Border>
        <ControlTemplate.Triggers>
          <Trigger Property='IsKeyboardFocused' Value='True'><Setter TargetName='b' Property='BorderBrush' Value='White'/></Trigger>
          <Trigger Property='IsMouseOver' Value='True'><Setter TargetName='b' Property='Opacity' Value='.88'/></Trigger>
          <Trigger Property='IsPressed' Value='True'><Setter TargetName='b' Property='Opacity' Value='.7'/></Trigger>
        </ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter>
    </Style>
  </Window.Resources>
  <Grid Margin='28'>
    <Border CornerRadius='26' Background='#F61C1C1E'><Border.Effect><DropShadowEffect BlurRadius='26' ShadowDepth='6' Direction='270' Opacity='.42'/></Border.Effect></Border>  <!-- apart from the words, which a shadow would blur -->
    <Border CornerRadius='26' BorderBrush='#33FFFFFF' BorderThickness='1' Padding='24,22,24,20'>
      <StackPanel>
        <TextBlock x:Name='title' TextWrapping='Wrap' FontFamily='Segoe UI Variable Display, Segoe UI' FontSize='19' FontWeight='SemiBold' Foreground='#F5F5F7'/>
        <TextBlock x:Name='detail' TextWrapping='Wrap' Margin='0,8,0,20' FontFamily='Segoe UI Variable Text, Segoe UI' FontSize='15' LineHeight='22' Foreground='#C7C7CC'/>
        <Grid><Grid.ColumnDefinitions><ColumnDefinition/><ColumnDefinition Width='12'/><ColumnDefinition/></Grid.ColumnDefinitions>
          <Button x:Name='no' Content='Cancel' Background='#3A3A3C' BorderBrush='#3A3A3C' Foreground='#F5F5F7'/>
          <Button x:Name='yes' Grid.Column='2' Background='#B58CFF' BorderBrush='#B58CFF' Foreground='#17111F' FontWeight='SemiBold'/>
        </Grid>
      </StackPanel>
    </Border>
  </Grid>
</Window>
"@
function Read-Answer($m) {
    $w = [Windows.Markup.XamlReader]::Parse($card)
    $w.FindName('title').Text = "$($m.title)"; $w.FindName('detail').Text = "$($m.detail)"
    $yes = $w.FindName('yes'); $no = $w.FindName('no'); $yes.Content = "$($m.yes)"
    $script:agreed = $false; $script:closing = $false
    $shut = { if (-not $script:closing) { $script:closing = $true; $w.Close() } }
    $yes.Add_Click({ $script:agreed = $true; & $shut }); $no.Add_Click({ & $shut })
    $w.Add_PreviewKeyDown({ if ($_.Key -eq 'Escape') { & $shut } })
    $w.Add_Loaded({ $w.Left = ([Windows.SystemParameters]::PrimaryScreenWidth - $w.ActualWidth) / 2; $w.Top = ([Windows.SystemParameters]::PrimaryScreenHeight - $w.ActualHeight) / 2 })
    $w.Add_ContentRendered({
        $null = $w.Activate(); $null = $no.Focus()  # a stray Enter means no
        $a = New-Object Windows.Media.Animation.DoubleAnimation 0, 1, (New-Object Windows.Duration ([TimeSpan]::FromMilliseconds(180)))
        $w.BeginAnimation([Windows.UIElement]::OpacityProperty, $a)
    })
    $late = New-Object Windows.Threading.DispatcherTimer; $late.Interval = [TimeSpan]::FromSeconds(90)
    $late.Add_Tick({ $late.Stop(); & $shut }); $late.Start()
    $null = $w.ShowDialog(); $late.Stop()
    @{ yes = [bool]$script:agreed }
}

$link = New-Object Net.Sockets.TcpClient '127.0.0.1', ([int]$env:JARVIS_PORT)
$utf8 = New-Object Text.UTF8Encoding $false
$reader = New-Object IO.StreamReader $link.GetStream(), $utf8
$writer = New-Object IO.StreamWriter $link.GetStream(), $utf8; $writer.AutoFlush = $true
$writer.WriteLine($env:JARVIS_KEY); $writer.WriteLine('ready')
while ($null -ne ($line = $reader.ReadLine())) {
    try { $m = $line | ConvertFrom-Json; $answer = if ($m.do -eq 'confirm') { Read-Answer $m } else { Read-Typed } } catch { $answer = @{ error = "$_" } }
    $writer.WriteLine((ConvertTo-Json -Compress -InputObject $answer))
}
