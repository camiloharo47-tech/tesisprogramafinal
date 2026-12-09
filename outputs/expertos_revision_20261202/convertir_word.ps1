$ErrorActionPreference = 'Stop'
$taskRoot = 'C:\Users\sebastian\Desktop\tesis_srs\outputs\expertos_20261202'
$wordInstance = New-Object -ComObject Word.Application
$wordInstance.Visible = $false
$wordInstance.DisplayAlerts = 0
try {
    $files = Get-ChildItem -LiteralPath $taskRoot -Recurse -File -Filter '*.docx'
    foreach ($file in $files) {
        $docObject = $null
        try {
            $docObject = $wordInstance.Documents.Open($file.FullName, $false, $true, $false)
            $docObject.Repaginate()
            $pdfPath = [System.IO.Path]::ChangeExtension($file.FullName, '.pdf')
            $docObject.ExportAsFixedFormat($pdfPath, 17)
            Write-Output "$($file.Name): $($docObject.ComputeStatistics(2)) páginas"
        } finally {
            if ($null -ne $docObject) { $docObject.Close(0); [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($docObject) }
        }
    }
} finally {
    $wordInstance.Quit()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($wordInstance)
}
