<#
.SYNOPSIS
    Slice a white-background grid sheet (e.g. 2x2 / 3x2), remove background via 4-edge BFS flood fill
    (preserving interior whites), apply 2px anti-halo defringe, tight-crop & export RGBA PNGs,
    and optionally render a dark-backdrop circular inspection board (#1E222B / #2E3442).
.NOTES
    Zero external dependencies on Windows (uses .NET System.Drawing + LockBits).
#>
param(
    [Parameter(Mandatory = $true)][string]$InputPath,
    [Parameter(Mandatory = $true)][string]$OutDir,
    [int]$Cols = 2,
    [int]$Rows = 2,
    [int]$Size = 256,
    [string]$Prefix = "icon",
    [string]$Names = "",
    [string]$DarkCheckPath = "",
    [int]$WhiteMinRgb = 226,
    [int]$WhiteMaxChroma = 24,
    [double]$PaddingRatio = 0.04
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Drawing

if (-not (Test-Path -LiteralPath $InputPath)) {
    throw "Input image not found: $InputPath"
}
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$code = @'
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;

public static class StickerCutoutHelper
{
    public static Bitmap ProcessTile(
        Bitmap src,
        int targetSize,
        int whiteMinRgb,
        int whiteMaxChroma,
        double paddingRatio)
    {
        int w = src.Width;
        int h = src.Height;

        Bitmap argb = new Bitmap(w, h, PixelFormat.Format32bppArgb);
        using (Graphics g = Graphics.FromImage(argb))
        {
            g.DrawImage(src, 0, 0, w, h);
        }

        Rectangle rect = new Rectangle(0, 0, w, h);
        BitmapData data = argb.LockBits(rect, ImageLockMode.ReadWrite, PixelFormat.Format32bppArgb);
        int stride = data.Stride;
        byte[] buf = new byte[stride * h];
        Marshal.Copy(data.Scan0, buf, 0, buf.Length);

        bool[] isBg = new bool[w * h];
        Queue<int> q = new Queue<int>(w * 4 + h * 4);

        Func<int, bool> isNearWhite = (int idx) =>
        {
            int x = idx % w;
            int y = idx / w;
            int off = y * stride + x * 4;
            int b = buf[off];
            int g = buf[off + 1];
            int r = buf[off + 2];
            int mn = Math.Min(r, Math.Min(g, b));
            int mx = Math.Max(r, Math.Max(g, b));
            return mn >= whiteMinRgb && (mx - mn) <= whiteMaxChroma;
        };

        Action<int, int> trySeed = (int x, int y) =>
        {
            int idx = y * w + x;
            if (!isBg[idx] && isNearWhite(idx))
            {
                isBg[idx] = true;
                q.Enqueue(idx);
            }
        };

        // 1. Seed 4 outer edges only (protects enclosed interior whites like white hair/horns/tail)
        for (int x = 0; x < w; x++) { trySeed(x, 0); trySeed(x, h - 1); }
        for (int y = 0; y < h; y++) { trySeed(0, y); trySeed(w - 1, y); }

        while (q.Count > 0)
        {
            int cur = q.Dequeue();
            int cx = cur % w;
            int cy = cur / w;

            if (cx > 0)     { int n = cur - 1; if (!isBg[n] && isNearWhite(n)) { isBg[n] = true; q.Enqueue(n); } }
            if (cx < w - 1) { int n = cur + 1; if (!isBg[n] && isNearWhite(n)) { isBg[n] = true; q.Enqueue(n); } }
            if (cy > 0)     { int n = cur - w; if (!isBg[n] && isNearWhite(n)) { isBg[n] = true; q.Enqueue(n); } }
            if (cy < h - 1) { int n = cur + w; if (!isBg[n] && isNearWhite(n)) { isBg[n] = true; q.Enqueue(n); } }
        }

        // Zero background alpha
        for (int y = 0; y < h; y++)
        {
            int rowOff = y * stride;
            int rowIdx = y * w;
            for (int x = 0; x < w; x++)
            {
                if (isBg[rowIdx + x])
                {
                    buf[rowOff + x * 4 + 3] = 0;
                }
            }
        }

        // 2. 2px Anti-Halo Defringe along exterior boundary (suppress white/gray fringe on dark UI)
        for (int y = 0; y < h; y++)
        {
            int rowOff = y * stride;
            int rowIdx = y * w;
            for (int x = 0; x < w; x++)
            {
                if (isBg[rowIdx + x]) continue;

                bool nearBg = false;
                for (int dy = -2; dy <= 2 && !nearBg; dy++)
                {
                    int ny = y + dy;
                    if (ny < 0 || ny >= h) continue;
                    int nRow = ny * w;
                    for (int dx = -2; dx <= 2; dx++)
                    {
                        int nx = x + dx;
                        if (nx < 0 || nx >= w) continue;
                        if (isBg[nRow + nx]) { nearBg = true; break; }
                    }
                }
                if (!nearBg) continue;

                int off = rowOff + x * 4;
                int b = buf[off];
                int g = buf[off + 1];
                int r = buf[off + 2];
                int mn = Math.Min(r, Math.Min(g, b));
                int mx = Math.Max(r, Math.Max(g, b));
                double lum = 0.299 * r + 0.587 * g + 0.114 * b;

                if ((mx - mn) <= 28 && lum > 110.0)
                {
                    double a = (242.0 - lum) / 140.0;
                    if (a < 0.0) a = 0.0;
                    if (a > 1.0) a = 1.0;

                    buf[off]     = 18; // B -> dark ink
                    buf[off + 1] = 16; // G
                    buf[off + 2] = 18; // R
                    buf[off + 3] = (byte)Math.Round(a * 255.0);
                }
            }
        }

        // 3. Find tight bounding box of visible pixels (Alpha > 16)
        int minX = w, minY = h, maxX = -1, maxY = -1;
        for (int y = 0; y < h; y++)
        {
            int rowOff = y * stride;
            for (int x = 0; x < w; x++)
            {
                if (buf[rowOff + x * 4 + 3] > 16)
                {
                    if (x < minX) minX = x;
                    if (x > maxX) maxX = x;
                    if (y < minY) minY = y;
                    if (y > maxY) maxY = y;
                }
            }
        }

        Marshal.Copy(buf, 0, data.Scan0, buf.Length);
        argb.UnlockBits(data);

        Bitmap output = new Bitmap(targetSize, targetSize, PixelFormat.Format32bppArgb);
        using (Graphics g = Graphics.FromImage(output))
        {
            g.Clear(Color.Transparent);
            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
            g.SmoothingMode = SmoothingMode.HighQuality;
            g.PixelOffsetMode = PixelOffsetMode.HighQuality;
            g.CompositingQuality = CompositingQuality.HighQuality;

            if (maxX >= minX && maxY >= minY)
            {
                int bw = maxX - minX + 1;
                int bh = maxY - minY + 1;
                int pad = (int)Math.Round(targetSize * paddingRatio);
                int avail = Math.Max(1, targetSize - pad * 2);
                double scale = Math.Min((double)avail / bw, (double)avail / bh);
                int dw = Math.Max(1, (int)Math.Round(bw * scale));
                int dh = Math.Max(1, (int)Math.Round(bh * scale));
                int dx = (targetSize - dw) / 2;
                int dy = (targetSize - dh) / 2;

                g.DrawImage(
                    argb,
                    new Rectangle(dx, dy, dw, dh),
                    new Rectangle(minX, minY, bw, bh),
                    GraphicsUnit.Pixel);
            }
        }
        argb.Dispose();
        return output;
    }
}
'@

if (-not ("StickerCutoutHelper" -as [type])) {
    Add-Type -TypeDefinition $code -ReferencedAssemblies @("System.Drawing")
}

$nameList = @()
if (-not [string]::IsNullOrWhiteSpace($Names)) {
    $nameList = $Names -split ',' | ForEach-Object { $_.Trim() }
}

$sheet = [System.Drawing.Image]::FromFile($InputPath)
try {
    $tileW = [int]($sheet.Width / $Cols)
    $tileH = [int]($sheet.Height / $Rows)
    $results = @()
    $index = 0

    for ($r = 0; $r -lt $Rows; $r++) {
        for ($c = 0; $c -lt $Cols; $c++) {
            $tile = New-Object System.Drawing.Bitmap($tileW, $tileH)
            $g = [System.Drawing.Graphics]::FromImage($tile)
            $g.DrawImage(
                $sheet,
                (New-Object System.Drawing.Rectangle(0, 0, $tileW, $tileH)),
                (New-Object System.Drawing.Rectangle(($c * $tileW), ($r * $tileH), $tileW, $tileH)),
                [System.Drawing.GraphicsUnit]::Pixel)
            $g.Dispose()

            $cut = [StickerCutoutHelper]::ProcessTile($tile, $Size, $WhiteMinRgb, $WhiteMaxChroma, $PaddingRatio)
            $tile.Dispose()

            $label = if ($index -lt $nameList.Count -and -not [string]::IsNullOrWhiteSpace($nameList[$index])) {
                $nameList[$index]
            } else {
                "{0}_{1:D2}" -f $Prefix, ($index + 1)
            }

            $outFile = Join-Path $OutDir ($label + ".png")
            $cut.Save($outFile, [System.Drawing.Imaging.ImageFormat]::Png)
            $results += [PSCustomObject]@{ Label = $label; Path = $outFile; Bitmap = $cut }
            Write-Host "Saved: $outFile"
            $index++
        }
    }

    if (-not [string]::IsNullOrWhiteSpace($DarkCheckPath)) {
        $checkDir = Split-Path -Parent $DarkCheckPath
        if ($checkDir) { New-Item -ItemType Directory -Force -Path $checkDir | Out-Null }

        $cell = 220
        $pad = 24
        $labelH = 30
        $boardW = $Cols * $cell + ($Cols + 1) * $pad
        $boardH = $Rows * ($cell + $labelH) + ($Rows + 1) * $pad

        $board = New-Object System.Drawing.Bitmap($boardW, $boardH)
        $g = [System.Drawing.Graphics]::FromImage($board)
        $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $g.Clear([System.Drawing.ColorTranslator]::FromHtml("#1E222B"))

        $circleBrush = New-Object System.Drawing.SolidBrush([System.Drawing.ColorTranslator]::FromHtml("#2E3442"))
        $ringPen = New-Object System.Drawing.Pen([System.Drawing.ColorTranslator]::FromHtml("#4A5368"), 2)
        $textBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::White)
        $font = New-Object System.Drawing.Font("Microsoft YaHei", 11, [System.Drawing.FontStyle]::Bold)
        $sf = New-Object System.Drawing.StringFormat
        $sf.Alignment = [System.Drawing.StringAlignment]::Center

        for ($i = 0; $i -lt $results.Count; $i++) {
            $r = [int][Math]::Floor($i / $Cols)
            $c = $i % $Cols
            $x = $pad + $c * ($cell + $pad)
            $y = $pad + $r * ($cell + $labelH + $pad)

            $g.FillEllipse($circleBrush, $x, $y, $cell, $cell)
            $g.DrawEllipse($ringPen, $x, $y, $cell, $cell)

            $iconInset = 18
            $g.DrawImage($results[$i].Bitmap, $x + $iconInset, $y + $iconInset, $cell - $iconInset * 2, $cell - $iconInset * 2)
            $g.DrawString($results[$i].Label, $font, $textBrush, ($x + $cell / 2), ($y + $cell + 6), $sf)
        }

        $board.Save($DarkCheckPath, [System.Drawing.Imaging.ImageFormat]::Png)
        Write-Host "Saved dark-bg inspection sheet: $DarkCheckPath"

        $sf.Dispose(); $font.Dispose(); $textBrush.Dispose(); $ringPen.Dispose(); $circleBrush.Dispose(); $g.Dispose(); $board.Dispose()
    }

    foreach ($item in $results) { $item.Bitmap.Dispose() }
}
finally {
    $sheet.Dispose()
}
