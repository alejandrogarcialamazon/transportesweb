<?php
// Inline strings preserve exact decimals, IDs, local dates, NULL markers and avoid formula injection.
function downloadXlsx(iterable $rows): never {
    $xml=fn($v)=>htmlspecialchars((string)$v,ENT_XML1|ENT_QUOTES|ENT_SUBSTITUTE,'UTF-8');
    $tmp=tempnam(sys_get_temp_dir(),'fraga-xlsx-');
    $sheetFile=tempnam(sys_get_temp_dir(),'fraga-sheet-');
    $handle=fopen($sheetFile,'wb');
    try {
        if(!$handle)throw new RuntimeException('XLSX');
        fwrite($handle,'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>');
        $writeRow=function(array $row) use($handle,$xml): void {
            fwrite($handle,'<row>');
            foreach($row as $v)fwrite($handle,'<c t="inlineStr"><is><t xml:space="preserve">'.$xml($v??'NULL').'</t></is></c>');
            fwrite($handle,'</row>');
        };
        $first=true;
        foreach($rows as $row) { if($first){$writeRow(array_keys($row));$first=false;} $writeRow(array_values($row)); }
        if($first)$writeRow(['Sin resultados']);
        fwrite($handle,'</sheetData></worksheet>');fclose($handle);$handle=null;
        $zip=new ZipArchive(); if($zip->open($tmp,ZipArchive::OVERWRITE)!==true) throw new RuntimeException('XLSX');
        $zip->addFromString('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>');
        $zip->addFromString('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>');
        $zip->addFromString('xl/workbook.xml','<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Consulta filtrada" sheetId="1" r:id="rId1"/></sheets></workbook>');
        $zip->addFromString('xl/_rels/workbook.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>');
        $zip->addFile($sheetFile,'xl/worksheets/sheet1.xml');$zip->close();
        header('Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');header('Content-Disposition: attachment; filename="informes-filtrados.xlsx"');header('Content-Length: '.filesize($tmp));readfile($tmp);
    } finally { if(is_resource($handle))fclose($handle); @unlink($tmp);@unlink($sheetFile); } exit;
}
