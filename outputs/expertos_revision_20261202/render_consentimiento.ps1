$ErrorActionPreference='Stop'
$wordInstance=New-Object -ComObject Word.Application
$wordInstance.Visible=$false
$wordInstance.DisplayAlerts=0
try {
 foreach ($taskPath in @('C:\Users\sebastian\Desktop\tesis_srs\outputs\expertos_revision_20261202\consentimiento_plantilla\Plantilla_original.docx','C:\Users\sebastian\Desktop\tesis_srs\outputs\expertos_20261202\Para_el_experto\00_Consentimiento_formato_original.docx')) {
  $taskDoc=$wordInstance.Documents.Open($taskPath,$false,$true,$false)
  try { $taskDoc.Repaginate();$taskDoc.ExportAsFixedFormat([IO.Path]::ChangeExtension($taskPath,'.pdf'),17);Write-Output "$taskPath : $($taskDoc.ComputeStatistics(2)) páginas" }
  finally {$taskDoc.Close(0)}
 }
} finally {$wordInstance.Quit()}
