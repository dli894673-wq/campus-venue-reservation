param(
    [string]$Report = "",
    [string]$Pdf = ""
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$docs = Join-Path $root "docs"
if (-not $Report) {
    $Report = (Get-ChildItem -LiteralPath $docs -Filter "11_*.docx" | Select-Object -First 1).FullName
}
if (-not $Report) { throw "Practice report DOCX was not found." }
if (-not $Pdf) {
    $Pdf = [System.IO.Path]::ChangeExtension($Report, ".pdf")
}
$word = $null
try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $doc = $word.Documents.Open($Report, $false, $false)
    $doc.Fields.Update() | Out-Null
    if ($doc.TablesOfContents.Count -gt 0) {
        $doc.TablesOfContents.Item(1).Update()
    }
    if ($doc.Paragraphs.Count -gt 0) {
        # Word requires a paragraph after the final table. Make that empty
        # paragraph tiny so it cannot spill onto a blank trailing page.
        $last = $doc.Paragraphs.Item($doc.Paragraphs.Count)
        $last.Range.Font.Size = 1
        $last.Range.ParagraphFormat.SpaceBefore = 0
        $last.Range.ParagraphFormat.SpaceAfter = 0
        $last.Range.ParagraphFormat.LineSpacing = 1
    }
    $doc.Repaginate()
    $pages = $doc.ComputeStatistics(2)
    if ($pages -gt 50) {
        $doc.Close()
        throw "Practice report has $pages pages; the assignment limit is 50."
    }
    $doc.Save()
    $doc.ExportAsFixedFormat($Pdf, 17)
    $doc.Close()
    Write-Output "Report TOC and fields updated with Microsoft Word; pages=$pages (limit 50); PDF=$Pdf"
}
finally {
    if ($word) { $word.Quit() }
}
