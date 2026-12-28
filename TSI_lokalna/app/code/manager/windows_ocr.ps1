param([Parameter(Mandatory=$true)][string]$ImagePath,[int]$PageIndex=0)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null=[Windows.Storage.FileAccessMode,Windows.Storage,ContentType=WindowsRuntime]
$null=[Windows.Storage.Streams.IRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.SoftwareBitmap,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Media.Ocr.OcrResult,Windows.Foundation,ContentType=WindowsRuntime]
function Wait-WinRT($Operation,[Type]$ReturnType){
 $tsiAsTask=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {$_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'} | Select-Object -First 1
 $tsiTask=$tsiAsTask.MakeGenericMethod($ReturnType).Invoke($null,@($Operation))
 $tsiTask.GetAwaiter().GetResult()
}
$tsiImageFile=Wait-WinRT ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ImagePath)) ([Windows.Storage.StorageFile])
if([IO.Path]::GetExtension($ImagePath).ToLowerInvariant() -eq '.pdf'){
 $null=[Windows.Data.Pdf.PdfDocument,Windows.Data.Pdf,ContentType=WindowsRuntime]
 $null=[Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
 $tsiPdf=Wait-WinRT ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($tsiImageFile)) ([Windows.Data.Pdf.PdfDocument])
 $tsiPage=$tsiPdf.GetPage($PageIndex)
 $tsiImageStream=New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
 $null=[Windows.Data.Pdf.PdfPageRenderOptions,Windows.Data.Pdf,ContentType=WindowsRuntime]
 $tsiRenderOptions=New-Object Windows.Data.Pdf.PdfPageRenderOptions
 $tsiRenderOptions.DestinationWidth=2200
 $tsiRender=$tsiPage.RenderToStreamAsync($tsiImageStream,$tsiRenderOptions)
 $tsiActionMethod=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {$_.Name -eq 'AsTask' -and -not $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction'} | Select-Object -First 1
 $tsiActionTask=$tsiActionMethod.Invoke($null,@($tsiRender));$null=$tsiActionTask.GetAwaiter().GetResult();$tsiImageStream.Seek(0)
}else{$tsiImageStream=Wait-WinRT ($tsiImageFile.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])}
try{
 $tsiDecoder=Wait-WinRT ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($tsiImageStream)) ([Windows.Graphics.Imaging.BitmapDecoder])
 $tsiBitmap=Wait-WinRT ($tsiDecoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
 $tsiOcrEngine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
 if($null -eq $tsiOcrEngine){throw 'Windows OCR language is unavailable'}
 $tsiOcrResult=Wait-WinRT ($tsiOcrEngine.RecognizeAsync($tsiBitmap)) ([Windows.Media.Ocr.OcrResult])
 @{text=($tsiOcrResult.Lines | ForEach-Object {$_.Text}) -join "`n";engine='Windows.Media.Ocr';language=$tsiOcrEngine.RecognizerLanguage.LanguageTag} | ConvertTo-Json -Compress
}finally{$tsiImageStream.Dispose()}
