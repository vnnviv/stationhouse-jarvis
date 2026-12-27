# Reads words on a picture and turns text into speech, with the parts built into Windows. Nothing goes online.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing, System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait() | Out-Null; $t.Result }
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$voice = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$pick = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.Language -like 'en-*' } | Sort-Object { $_.DisplayName -notmatch 'Natural' }, { $_.Language -ne 'en-US' }, { $_.DisplayName -notmatch 'Mark' } | Select-Object -First 1
if ($pick) { $voice.Voice = $pick }

function Read-Words($path) {
    $file = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($path)) ([Windows.Storage.StorageFile])
    $stream = Wait-Op ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    try {
        $decoder = Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bitmap = Wait-Op ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $w = $bitmap.PixelWidth; $h = $bitmap.PixelHeight
        $lines = @(foreach ($line in (Wait-Op ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])).Lines) {
            $r = $line.Words | ForEach-Object { $_.BoundingRect }
            $x = ($r | Measure-Object X -Minimum).Minimum; $y = ($r | Measure-Object Y -Minimum).Minimum
            $x2 = ($r | ForEach-Object { $_.X + $_.Width } | Measure-Object -Maximum).Maximum
            $y2 = ($r | ForEach-Object { $_.Y + $_.Height } | Measure-Object -Maximum).Maximum
            , @($line.Text, ($x / $w), ($y / $h), (($x2 - $x) / $w), (($y2 - $y) / $h),
                @($line.Words | ForEach-Object { , @($_.Text, ($_.BoundingRect.X / $w), ($_.BoundingRect.Y / $h), ($_.BoundingRect.Width / $w), ($_.BoundingRect.Height / $h)) }))
        })
        @{ lines = $lines }
    } finally { $stream.Dispose() }
}
function Save-Resized($from, $to, $side, $kind) {
    $a = [Drawing.Image]::FromFile($from)
    try {
        $k = $side / [Math]::Max($a.Width, $a.Height)
        $b = New-Object Drawing.Bitmap ([int]($a.Width * $k)), ([int]($a.Height * $k))
        $g = [Drawing.Graphics]::FromImage($b); $g.InterpolationMode = 'HighQualityBicubic'; $g.DrawImage($a, 0, 0, $b.Width, $b.Height); $g.Dispose()
        $b.Save($to, $kind); $b.Dispose()
    } finally { $a.Dispose() }
}
function Save-Speech($text, $path) {
    $s = Wait-Op ($voice.SynthesizeTextToStreamAsync($text)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
    $in = [IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($s.GetInputStreamAt(0)); $out = [IO.File]::Create($path)
    try { $in.CopyTo($out) } finally { $out.Close(); $in.Dispose(); $s.Dispose() }
    @{ ok = $true }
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
            'read' { Save-Resized $m.path $m.large 2880 ([Drawing.Imaging.ImageFormat]::Bmp); Read-Words $m.large }
            'shrink' { Save-Resized $m.path $m.to 1024 ([Drawing.Imaging.ImageFormat]::Jpeg); @{ ok = $true } }
            'speak' { Save-Speech $m.text $m.to }
        }
    } catch { $answer = @{ error = "$_" } }
    $writer.WriteLine((ConvertTo-Json -Compress -Depth 7 -InputObject $answer))
}
