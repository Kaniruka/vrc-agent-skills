<#
.SYNOPSIS
  Generate 30 white-silhouette 256x256 RGBA UI icons and a dark-background QA contact sheet.

.DESCRIPTION
  Drawing primitives provided:
    - New-Canvas / Save-Icon / New-Pen
    - Draw-Sparkle / Draw-Badge / Draw-Heart / Draw-Blade / Draw-GlowStick
    - Draw-Hand / Draw-Gear / Draw-Pin / Draw-TailShape

  30 output files written to -OutDir:
    1.  UI_Preset.png            11. UI_Gesture1.png          21. UI_KnifeR.png
    2.  UI_Hair.png              12. UI_Gesture2.png          22. UI_WorldPinL.png
    3.  UI_HairColor.png         13. UI_Camera.png            23. UI_WorldPinR.png
    4.  UI_Clothes.png           14. UI_Backlight.png         24. UI_KnifeOption.png
    5.  UI_Accessory.png         15. UI_Food.png              25. UI_LightSpeed.png
    6.  UI_Expression.png        16. UI_TailSwish.png         26. UI_HandLock.png
    7.  UI_Addons.png            17. UI_TailLeft.png          27. UI_PenlightL.png
    8.  UI_GestureVar.png        18. UI_TailRight.png         28. UI_PenlightR.png
    9.  UI_GestureHeart.png      19. UI_KnifeFolder.png       29. UI_PenlightLight.png
    10. UI_GestureNadeLoop.png   20. UI_KnifeL.png            30. UI_PowerToggle.png
#>

param(
    [Parameter(Mandatory = $true)][string]$OutDir,
    [Parameter(Mandatory = $true)][string]$PreviewDir
)

$ErrorActionPreference = 'Stop'

Add-Type -AssemblyName System.Drawing

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
New-Item -ItemType Directory -Force -Path $PreviewDir | Out-Null

$S = 512
$OUT = 256
$white = [System.Drawing.Color]::FromArgb(255, 250, 250, 252)
$softWhite = [System.Drawing.Color]::FromArgb(215, 240, 244, 255)
$darkBadge = [System.Drawing.Color]::FromArgb(235, 32, 38, 52)
$whiteBrush = New-Object System.Drawing.SolidBrush($white)
$softBrush = New-Object System.Drawing.SolidBrush($softWhite)
$darkBrush = New-Object System.Drawing.SolidBrush($darkBadge)

function New-Canvas {
    $bmp = New-Object System.Drawing.Bitmap($S, $S, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
    $g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $g.Clear([System.Drawing.Color]::Transparent)
    return @($bmp, $g)
}

function Save-Icon($bmp, $g, $name) {
    $g.Dispose()
    $dst = New-Object System.Drawing.Bitmap($OUT, $OUT, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $dg = [System.Drawing.Graphics]::FromImage($dst)
    $dg.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $dg.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
    $dg.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $dg.DrawImage($bmp, 0, 0, $OUT, $OUT)
    $dg.Dispose()
    $bmp.Dispose()
    $path = Join-Path $OutDir $name
    $dst.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
    $dst.Dispose()
    return $path
}

function New-Pen($width, $color = $null) {
    if ($null -eq $color) { $color = $white }
    $p = New-Object System.Drawing.Pen($color, $width)
    $p.StartCap = [System.Drawing.Drawing2D.LineCap]::Round
    $p.EndCap = [System.Drawing.Drawing2D.LineCap]::Round
    $p.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
    return $p
}

function Draw-Sparkle($g, $cx, $cy, $r, $brush) {
    $pts = [System.Drawing.PointF[]]@(
        [System.Drawing.PointF]::new($cx, $cy - $r),
        [System.Drawing.PointF]::new($cx + $r * 0.28, $cy - $r * 0.28),
        [System.Drawing.PointF]::new($cx + $r, $cy),
        [System.Drawing.PointF]::new($cx + $r * 0.28, $cy + $r * 0.28),
        [System.Drawing.PointF]::new($cx, $cy + $r),
        [System.Drawing.PointF]::new($cx - $r * 0.28, $cy + $r * 0.28),
        [System.Drawing.PointF]::new($cx - $r, $cy),
        [System.Drawing.PointF]::new($cx - $r * 0.28, $cy - $r * 0.28)
    )
    $g.FillPolygon($brush, $pts)
}

function Draw-Badge($g, $text, $cx = 388, $cy = 388, $r = 74) {
    $g.FillEllipse($darkBrush, $cx - $r - 10, $cy - $r - 10, ($r + 10) * 2, ($r + 10) * 2)
    $p = New-Pen 12
    $g.DrawEllipse($p, $cx - $r, $cy - $r, $r * 2, $r * 2)
    $p.Dispose()
    $font = New-Object System.Drawing.Font('Segoe UI', 86, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = [System.Drawing.StringAlignment]::Center
    $sf.LineAlignment = [System.Drawing.StringAlignment]::Center
    $g.DrawString($text, $font, $whiteBrush, [System.Drawing.RectangleF]::new($cx - $r, $cy - $r + 3, $r * 2, $r * 2), $sf)
    $font.Dispose(); $sf.Dispose()
}

function Draw-Heart($g, $cx, $cy, $scale, $brush) {
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $w = 100 * $scale; $h = 90 * $scale
    $path.AddBezier($cx, $cy + $h * 0.48, $cx - $w * 1.08, $cy - $h * 0.08, $cx - $w * 0.72, $cy - $h * 0.92, $cx, $cy - $h * 0.32)
    $path.AddBezier($cx, $cy - $h * 0.32, $cx + $w * 0.72, $cy - $h * 0.92, $cx + $w * 1.08, $cy - $h * 0.08, $cx, $cy + $h * 0.48)
    $path.CloseFigure()
    $g.FillPath($brush, $path)
    $path.Dispose()
}

function Draw-Blade($g, $cx, $cy, $scale = 1.0) {
    $state = $g.Save()
    $g.TranslateTransform($cx, $cy)
    $g.RotateTransform(-42)
    $g.ScaleTransform($scale, $scale)
    # Blade
    $blade = [System.Drawing.PointF[]]@(
        [System.Drawing.PointF]::new(-25, -24),
        [System.Drawing.PointF]::new(140, -24),
        [System.Drawing.PointF]::new(195, 10),
        [System.Drawing.PointF]::new(115, 28),
        [System.Drawing.PointF]::new(-25, 28)
    )
    $g.FillPolygon($whiteBrush, $blade)
    # Guard
    $g.FillRectangle($whiteBrush, -46, -44, 24, 88)
    # Handle
    $g.FillRectangle($softBrush, -148, -22, 102, 44)
    $g.FillEllipse($softBrush, -166, -22, 36, 44)
    $g.Restore($state)
}

function Draw-GlowStick($g, $cx, $cy, $scale = 1.0) {
    $state = $g.Save()
    $g.TranslateTransform($cx, $cy)
    $g.RotateTransform(-42)
    $g.ScaleTransform($scale, $scale)
    # Glow tube (rounded rect)
    $p = New-Pen 54 $white
    $g.DrawLine($p, -10, 0, 145, 0)
    $p.Dispose()
    # Rays
    $pr = New-Pen 14 $softWhite
    $g.DrawLine($pr, 155, -52, 185, -78)
    $g.DrawLine($pr, 188, 0, 224, 0)
    $g.DrawLine($pr, 155, 52, 185, 78)
    $g.DrawLine($pr, 65, -56, 65, -90)
    $g.DrawLine($pr, 65, 56, 65, 90)
    $pr.Dispose()
    # Handle
    $ph = New-Pen 42 ([System.Drawing.Color]::FromArgb(190, 200, 210, 230))
    $g.DrawLine($ph, -135, 0, -45, 0)
    $ph.Dispose()
    $g.Restore($state)
}

function Draw-Hand($g, $cx, $cy, $scale = 1.0) {
    $state = $g.Save()
    $g.TranslateTransform($cx, $cy)
    $g.ScaleTransform($scale, $scale)
    $p = New-Pen 34
    # 4 fingers
    $g.DrawLine($p, -66, -20, -66, -102)
    $g.DrawLine($p, -22, -25, -22, -125)
    $g.DrawLine($p, 22, -25, 22, -118)
    $g.DrawLine($p, 66, -15, 66, -90)
    # Thumb
    $g.DrawLine($p, -82, 48, -122, -6)
    $p.Dispose()
    # Palm
    $g.FillEllipse($whiteBrush, -84, -36, 168, 156)
    $g.Restore($state)
}

function Draw-Gear($g, $cx, $cy, $outerR, $innerR, $teeth) {
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    for ($i = 0; $i -lt $teeth; $i++) {
        $a0 = ($i * 2 * [Math]::PI) / $teeth
        $a1 = $a0 + ([Math]::PI / $teeth) * 0.45
        $a2 = $a0 + ([Math]::PI / $teeth) * 0.95
        $a3 = $a0 + ([Math]::PI / $teeth) * 1.45
        $pts = [System.Drawing.PointF[]]@(
            [System.Drawing.PointF]::new($cx + [Math]::Cos($a0) * ($outerR - 36), $cy + [Math]::Sin($a0) * ($outerR - 36)),
            [System.Drawing.PointF]::new($cx + [Math]::Cos($a1) * $outerR, $cy + [Math]::Sin($a1) * $outerR),
            [System.Drawing.PointF]::new($cx + [Math]::Cos($a2) * $outerR, $cy + [Math]::Sin($a2) * $outerR),
            [System.Drawing.PointF]::new($cx + [Math]::Cos($a3) * ($outerR - 36), $cy + [Math]::Sin($a3) * ($outerR - 36))
        )
        $g.FillPolygon($whiteBrush, $pts)
    }
    $g.FillEllipse($whiteBrush, $cx - ($outerR - 32), $cy - ($outerR - 32), ($outerR - 32) * 2, ($outerR - 32) * 2)
    $g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
    $g.FillEllipse([System.Drawing.Brushes]::Transparent, $cx - $innerR, $cy - $innerR, $innerR * 2, $innerR * 2)
    $g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
    $path.Dispose()
}

function Draw-Pin($g, $cx, $cy, $scale = 1.0) {
    $state = $g.Save()
    $g.TranslateTransform($cx, $cy)
    $g.ScaleTransform($scale, $scale)
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $path.AddArc(-105, -155, 210, 210, 155, 230)
    $path.AddLine(95, -5, 0, 155)
    $path.AddLine(0, 155, -95, -5)
    $path.CloseFigure()
    $g.FillPath($whiteBrush, $path)
    $path.Dispose()
    $g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
    $g.FillEllipse([System.Drawing.Brushes]::Transparent, -44, -94, 88, 88)
    $g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
    $g.Restore($state)
}

$files = @()

# 1. UI_Preset.png (Hanger + sparkle)
$bmp, $g = New-Canvas
$p = New-Pen 28
$g.DrawArc($p, 212, 92, 88, 88, 180, 260)
$g.DrawLine($p, 256, 180, 256, 218)
$g.DrawLine($p, 256, 218, 92, 344)
$g.DrawLine($p, 256, 218, 420, 344)
$g.DrawLine($p, 92, 344, 420, 344)
$p.Dispose()
Draw-Sparkle $g 396 136 52 $whiteBrush
Draw-Sparkle $g 124 164 30 $softBrush
$files += Save-Icon $bmp $g 'UI_Preset.png'

# 2. UI_Hair.png (Cute stylized hair + cat ears)
$bmp, $g = New-Canvas
$path = New-Object System.Drawing.Drawing2D.GraphicsPath
$path.AddBezier(256, 86, 118, 86, 82, 224, 96, 408)
$path.AddBezier(96, 408, 134, 386, 160, 336, 166, 260)
$path.AddBezier(166, 260, 198, 228, 228, 182, 256, 166)
$path.AddBezier(256, 166, 284, 182, 314, 228, 346, 260)
$path.AddBezier(346, 260, 352, 336, 378, 386, 416, 408)
$path.AddBezier(416, 408, 430, 224, 394, 86, 256, 86)
$path.CloseFigure()
$g.FillPath($whiteBrush, $path)
$path.Dispose()
$eL = [System.Drawing.PointF[]]@([System.Drawing.PointF]::new(150,126),[System.Drawing.PointF]::new(124,62),[System.Drawing.PointF]::new(204,96))
$eR = [System.Drawing.PointF[]]@([System.Drawing.PointF]::new(362,126),[System.Drawing.PointF]::new(388,62),[System.Drawing.PointF]::new(308,96))
$g.FillPolygon($whiteBrush, $eL)
$g.FillPolygon($whiteBrush, $eR)
$files += Save-Icon $bmp $g 'UI_Hair.png'

# 3. UI_HairColor.png (Artist palette with preset color dots)
$bmp, $g = New-Canvas
$g.FillEllipse($whiteBrush, 72, 92, 368, 328)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillEllipse([System.Drawing.Brushes]::Transparent, 284, 268, 124, 108)
$g.FillEllipse([System.Drawing.Brushes]::Transparent, 320, 318, 56, 52)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
$bCoral = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 242, 132, 138))
$bLilac = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 198, 152, 240))
$bRed = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 188, 36, 56))
$bGold = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 232, 214, 186))
$g.FillEllipse($bGold, 134, 178, 62, 62)
$g.FillEllipse($bCoral, 208, 126, 66, 66)
$g.FillEllipse($bLilac, 302, 146, 66, 66)
$g.FillEllipse($bRed, 148, 272, 66, 66)
$bCoral.Dispose(); $bLilac.Dispose(); $bRed.Dispose(); $bGold.Dispose()
$files += Save-Icon $bmp $g 'UI_HairColor.png'

# 4. UI_Clothes.png (Clean shirt silhouette)
$bmp, $g = New-Canvas
$pts = [System.Drawing.PointF[]]@(
    [System.Drawing.PointF]::new(186, 102),
    [System.Drawing.PointF]::new(86, 168),
    [System.Drawing.PointF]::new(118, 250),
    [System.Drawing.PointF]::new(166, 224),
    [System.Drawing.PointF]::new(166, 412),
    [System.Drawing.PointF]::new(346, 412),
    [System.Drawing.PointF]::new(346, 224),
    [System.Drawing.PointF]::new(394, 250),
    [System.Drawing.PointF]::new(426, 168),
    [System.Drawing.PointF]::new(326, 102)
)
$g.FillPolygon($whiteBrush, $pts)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillEllipse([System.Drawing.Brushes]::Transparent, 206, 68, 100, 76)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
$files += Save-Icon $bmp $g 'UI_Clothes.png'

# 5. UI_Accessory.png (Sparkling diamond gem)
$bmp, $g = New-Canvas
$top = [System.Drawing.PointF[]]@([System.Drawing.PointF]::new(152,126),[System.Drawing.PointF]::new(360,126),[System.Drawing.PointF]::new(432,216),[System.Drawing.PointF]::new(80,216))
$bot = [System.Drawing.PointF[]]@([System.Drawing.PointF]::new(80,216),[System.Drawing.PointF]::new(432,216),[System.Drawing.PointF]::new(256,418))
$g.FillPolygon($whiteBrush, $top)
$g.FillPolygon($softBrush, $bot)
$p = New-Pen 14 $darkBadge
$g.DrawLine($p, 80, 216, 432, 216)
$g.DrawLine($p, 198, 126, 174, 216)
$g.DrawLine($p, 314, 126, 338, 216)
$g.DrawLine($p, 174, 216, 256, 418)
$g.DrawLine($p, 338, 216, 256, 418)
$p.Dispose()
Draw-Sparkle $g 404 110 38 $whiteBrush
$files += Save-Icon $bmp $g 'UI_Accessory.png'

# 6. UI_Expression.png (Cute happy face)
$bmp, $g = New-Canvas
$p = New-Pen 26
$g.DrawEllipse($p, 86, 86, 340, 340)
$g.DrawArc($p, 152, 184, 72, 66, 200, 140)
$g.DrawArc($p, 288, 184, 72, 66, 200, 140)
$g.DrawArc($p, 178, 240, 156, 110, 20, 140)
$p.Dispose()
$files += Save-Icon $bmp $g 'UI_Expression.png'

# 7. UI_Addons.png (Clean plugin blocks)
$bmp, $g = New-Canvas
$g.FillRectangle($whiteBrush, 108, 108, 134, 134)
$g.FillRectangle($whiteBrush, 108, 270, 134, 134)
$g.FillRectangle($whiteBrush, 270, 270, 134, 134)
$state = $g.Save()
$g.TranslateTransform(354, 158)
$g.RotateTransform(14)
$g.FillRectangle($softBrush, -62, -62, 124, 124)
$g.Restore($state)
$files += Save-Icon $bmp $g 'UI_Addons.png'

# 8. UI_GestureVar.png (Hand + sparkles)
$bmp, $g = New-Canvas
Draw-Hand $g 236 286 1.05
Draw-Sparkle $g 396 142 54 $whiteBrush
Draw-Sparkle $g 386 244 28 $softBrush
$files += Save-Icon $bmp $g 'UI_GestureVar.png'

# 9. UI_GestureHeart.png (Heart + sparkles)
$bmp, $g = New-Canvas
Draw-Heart $g 256 270 1.65 $whiteBrush
Draw-Sparkle $g 404 128 46 $softBrush
Draw-Sparkle $g 114 390 34 $softBrush
$files += Save-Icon $bmp $g 'UI_GestureHeart.png'

# 10. UI_GestureNadeLoop.png (Hand + circular loop arrows)
$bmp, $g = New-Canvas
Draw-Hand $g 256 276 0.85
$p = New-Pen 24 $softWhite
$g.DrawArc($p, 74, 74, 364, 364, 210, 135)
$g.DrawArc($p, 74, 74, 364, 364, 30, 135)
$p.Dispose()
$a1 = [System.Drawing.PointF[]]@([System.Drawing.PointF]::new(418,162),[System.Drawing.PointF]::new(362,158),[System.Drawing.PointF]::new(398,112))
$a2 = [System.Drawing.PointF[]]@([System.Drawing.PointF]::new(94,350),[System.Drawing.PointF]::new(150,354),[System.Drawing.PointF]::new(114,400))
$g.FillPolygon($softBrush, $a1)
$g.FillPolygon($softBrush, $a2)
$files += Save-Icon $bmp $g 'UI_GestureNadeLoop.png'

# 11. UI_Gesture1.png & 12. UI_Gesture2.png
$bmp, $g = New-Canvas
Draw-Hand $g 226 266 0.95
Draw-Badge $g '1' 386 386 72
$files += Save-Icon $bmp $g 'UI_Gesture1.png'

$bmp, $g = New-Canvas
Draw-Hand $g 226 266 0.95
Draw-Badge $g '2' 386 386 72
$files += Save-Icon $bmp $g 'UI_Gesture2.png'

# 13. UI_Camera.png
$bmp, $g = New-Canvas
$g.FillRectangle($whiteBrush, 78, 162, 356, 232)
$topC = [System.Drawing.PointF[]]@([System.Drawing.PointF]::new(168,162),[System.Drawing.PointF]::new(198,110),[System.Drawing.PointF]::new(314,110),[System.Drawing.PointF]::new(344,162))
$g.FillPolygon($whiteBrush, $topC)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillEllipse([System.Drawing.Brushes]::Transparent, 174, 198, 164, 164)
$g.FillEllipse([System.Drawing.Brushes]::Transparent, 364, 186, 36, 36)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
$g.FillEllipse($whiteBrush, 212, 236, 88, 88)
$files += Save-Icon $bmp $g 'UI_Camera.png'

# 14. UI_Backlight.png (Sun / Rim backlight)
$bmp, $g = New-Canvas
$g.FillEllipse($whiteBrush, 168, 168, 176, 176)
$p = New-Pen 28
for ($i = 0; $i -lt 8; $i++) {
    $a = $i * [Math]::PI / 4
    $g.DrawLine($p, [float](256 + [Math]::Cos($a) * 124), [float](256 + [Math]::Sin($a) * 124), [float](256 + [Math]::Cos($a) * 176), [float](256 + [Math]::Sin($a) * 176))
}
$p.Dispose()
$files += Save-Icon $bmp $g 'UI_Backlight.png'

# 15. UI_Food.png (Wrapped candy)
$bmp, $g = New-Canvas
$state = $g.Save()
$g.TranslateTransform(256, 256)
$g.RotateTransform(-35)
$g.FillEllipse($whiteBrush, -108, -82, 216, 164)
$wL = [System.Drawing.PointF[]]@([System.Drawing.PointF]::new(-100,0),[System.Drawing.PointF]::new(-188,-66),[System.Drawing.PointF]::new(-168,0),[System.Drawing.PointF]::new(-188,66))
$wR = [System.Drawing.PointF[]]@([System.Drawing.PointF]::new(100,0),[System.Drawing.PointF]::new(188,-66),[System.Drawing.PointF]::new(168,0),[System.Drawing.PointF]::new(188,66))
$g.FillPolygon($softBrush, $wL)
$g.FillPolygon($softBrush, $wR)
$p = New-Pen 16 $darkBadge
$g.DrawArc($p, -60, -56, 120, 112, 160, 190)
$p.Dispose()
$g.Restore($state)
$files += Save-Icon $bmp $g 'UI_Food.png'

# 16. UI_TailSwish.png, 17. UI_TailLeft.png, 18. UI_TailRight.png
function Draw-TailShape($g) {
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $path.AddBezier(256, 396, 178, 336, 168, 216, 256, 108)
    $path.AddBezier(256, 108, 344, 216, 334, 336, 256, 396)
    $path.CloseFigure()
    $g.FillPath($whiteBrush, $path)
    $path.Dispose()
}

$bmp, $g = New-Canvas
Draw-TailShape $g
$p = New-Pen 24 $softWhite
$g.DrawArc($p, 84, 152, 344, 220, 155, 50)
$g.DrawArc($p, 84, 152, 344, 220, -25, 50)
$p.Dispose()
$files += Save-Icon $bmp $g 'UI_TailSwish.png'

$bmp, $g = New-Canvas
Draw-TailShape $g
$p = New-Pen 28 $white
$g.DrawArc($p, 78, 116, 356, 280, 130, 120)
$p.Dispose()
$aL = [System.Drawing.PointF[]]@([System.Drawing.PointF]::new(96,296),[System.Drawing.PointF]::new(158,284),[System.Drawing.PointF]::new(112,354))
$g.FillPolygon($whiteBrush, $aL)
$files += Save-Icon $bmp $g 'UI_TailLeft.png'

$bmp, $g = New-Canvas
Draw-TailShape $g
$p = New-Pen 28 $white
$g.DrawArc($p, 78, 116, 356, 280, -70, 120)
$p.Dispose()
$aR = [System.Drawing.PointF[]]@([System.Drawing.PointF]::new(416,296),[System.Drawing.PointF]::new(354,284),[System.Drawing.PointF]::new(400,354))
$g.FillPolygon($whiteBrush, $aR)
$files += Save-Icon $bmp $g 'UI_TailRight.png'

# 19. UI_KnifeFolder.png (Crossed blade + glowstick)
$bmp, $g = New-Canvas
Draw-Blade $g 248 256 0.92
$state = $g.Save()
$g.TranslateTransform(264, 256)
$g.ScaleTransform(-1, 1)
Draw-GlowStick $g 0 0 0.78
$g.Restore($state)
$files += Save-Icon $bmp $g 'UI_KnifeFolder.png'

# 20. UI_KnifeL.png & 21. UI_KnifeR.png
$bmp, $g = New-Canvas
Draw-Blade $g 232 232 0.95
Draw-Badge $g 'L' 386 386 72
$files += Save-Icon $bmp $g 'UI_KnifeL.png'

$bmp, $g = New-Canvas
Draw-Blade $g 232 232 0.95
Draw-Badge $g 'R' 386 386 72
$files += Save-Icon $bmp $g 'UI_KnifeR.png'

# 22. UI_WorldPinL.png & 23. UI_WorldPinR.png
$bmp, $g = New-Canvas
Draw-Pin $g 228 242 0.95
Draw-Badge $g 'L' 386 386 72
$files += Save-Icon $bmp $g 'UI_WorldPinL.png'

$bmp, $g = New-Canvas
Draw-Pin $g 228 242 0.95
Draw-Badge $g 'R' 386 386 72
$files += Save-Icon $bmp $g 'UI_WorldPinR.png'

# 24. UI_KnifeOption.png (Settings gear)
$bmp, $g = New-Canvas
Draw-Gear $g 256 256 178 62 8
$files += Save-Icon $bmp $g 'UI_KnifeOption.png'

# 25. UI_LightSpeed.png (Speedometer gauge)
$bmp, $g = New-Canvas
$p = New-Pen 30
$g.DrawArc($p, 84, 114, 344, 344, 155, 230)
$g.DrawLine($p, 256, 296, 354, 198)
$p.Dispose()
$g.FillEllipse($whiteBrush, 224, 264, 64, 64)
$files += Save-Icon $bmp $g 'UI_LightSpeed.png'

# 26. UI_HandLock.png (Padlock)
$bmp, $g = New-Canvas
$p = New-Pen 34
$g.DrawArc($p, 162, 86, 188, 200, 180, 180)
$g.DrawLine($p, 162, 186, 162, 236)
$g.DrawLine($p, 350, 186, 350, 236)
$p.Dispose()
$g.FillRectangle($whiteBrush, 116, 224, 280, 198)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillEllipse([System.Drawing.Brushes]::Transparent, 226, 276, 60, 60)
$g.FillRectangle([System.Drawing.Brushes]::Transparent, 242, 320, 28, 56)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
$files += Save-Icon $bmp $g 'UI_HandLock.png'

# 27. UI_PenlightL.png & 28. UI_PenlightR.png
$bmp, $g = New-Canvas
Draw-GlowStick $g 228 236 0.92
Draw-Badge $g 'L' 386 386 72
$files += Save-Icon $bmp $g 'UI_PenlightL.png'

$bmp, $g = New-Canvas
Draw-GlowStick $g 228 236 0.92
Draw-Badge $g 'R' 386 386 72
$files += Save-Icon $bmp $g 'UI_PenlightR.png'

# 29. UI_PenlightLight.png (Lightbulb)
$bmp, $g = New-Canvas
$g.FillEllipse($whiteBrush, 146, 98, 220, 220)
$g.FillRectangle($whiteBrush, 194, 286, 124, 72)
$p = New-Pen 24 $softWhite
$g.DrawLine($p, 204, 384, 308, 384)
$g.DrawLine($p, 220, 418, 292, 418)
$p.Dispose()
Draw-Sparkle $g 404 128 36 $softBrush
$files += Save-Icon $bmp $g 'UI_PenlightLight.png'

# 30. UI_PowerToggle.png (Power icon for NadeSystem Enable)
$bmp, $g = New-Canvas
$p = New-Pen 36
$g.DrawArc($p, 108, 122, 296, 296, -50, 280)
$g.DrawLine($p, 256, 86, 256, 242)
$p.Dispose()
$files += Save-Icon $bmp $g 'UI_PowerToggle.png'

# Build dark-background QA contact sheet (#1E222B bg + #2E3442 tile)
$cols = 6
$rows = [Math]::Ceiling($files.Count / $cols)
$cell = 160
$sheet = New-Object System.Drawing.Bitmap(($cols * $cell), ($rows * $cell), [System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
$sg = [System.Drawing.Graphics]::FromImage($sheet)
$sg.Clear([System.Drawing.Color]::FromArgb(30, 34, 43))
$tileBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(46, 52, 66))
for ($i = 0; $i -lt $files.Count; $i++) {
    $c = $i % $cols
    $r = [Math]::Floor($i / $cols)
    $x = $c * $cell; $y = $r * $cell
    $sg.FillEllipse($tileBrush, $x + 12, $y + 12, $cell - 24, $cell - 24)
    $img = [System.Drawing.Image]::FromFile($files[$i])
    $sg.DrawImage($img, $x + 24, $y + 24, $cell - 48, $cell - 48)
    $img.Dispose()
}
$tileBrush.Dispose(); $sg.Dispose()
$sheetPath = Join-Path $PreviewDir 'sheet_ui_icons.png'
$sheet.Save($sheetPath, [System.Drawing.Imaging.ImageFormat]::Png)
$sheet.Dispose()
Write-Output "Generated $($files.Count) UI icons -> $sheetPath"
