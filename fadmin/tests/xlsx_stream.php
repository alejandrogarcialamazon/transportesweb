<?php
require '/var/www/fraga/src/xlsx.php';
function syntheticRows(): Generator {
 for($i=0;$i<20000;$i++)yield ['ID'=>(string)$i,'DECIMAL'=>'1234567890123456.78','TEXTO'=>'Ñandú sintético','FORMULA'=>'=SUM(1,2)','NULO'=>null];
}
downloadXlsx(syntheticRows());
