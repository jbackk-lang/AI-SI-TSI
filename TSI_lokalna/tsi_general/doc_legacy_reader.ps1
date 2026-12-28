$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
$word=$null
$document=$null
$previousLinks=$null
$saveChanges=0
try {
    $word=New-Object -ComObject Word.Application
    $word.Visible=$false
    $word.DisplayAlerts=0
    $word.AutomationSecurity=3
    $previousLinks=$word.Options.UpdateLinksAtOpen
    $word.Options.UpdateLinksAtOpen=$false
    $document=$word.Documents.Open($env:TSI_DOCUMENT_INPUT,$false,$true,$false,'tsi-no-password')
    $formulas=@()
    foreach ($equation in $document.OMaths) { $formulas+=@{text=$equation.Range.Text;requires_review=$true} }
    @{text=$document.Content.Text;formulas=$formulas;reader='Microsoft Word read-only; macros disabled'} | ConvertTo-Json -Depth 5 -Compress
} catch {
    @{error='Nie udało się odczytać DOC. Wymagany jest Microsoft Word; dokument z hasłem lub uszkodzony zapisz jako DOCX lub TXT.'} | ConvertTo-Json -Compress
    exit 1
} finally {
    if ($null -ne $document) { $document.Close([ref]$saveChanges); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($document) }
    if ($null -ne $word) { if ($null -ne $previousLinks) { $word.Options.UpdateLinksAtOpen=$previousLinks }; $word.Quit([ref]$saveChanges); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word) }
}
