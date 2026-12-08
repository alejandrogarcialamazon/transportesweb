<?php
require __DIR__.'/../src/bootstrap.php';
$command=$argv[1]??'';
if($command==='migrate') {
    db()->exec('CREATE TABLE IF NOT EXISTS migraciones (nombre VARCHAR(100) PRIMARY KEY, aplicado DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP) ENGINE=InnoDB');
    foreach(glob(__DIR__.'/../migrations/*.sql') as $file) {
        $name=basename($file); if(query('SELECT nombre FROM migraciones WHERE nombre=?',[$name])->fetch()) continue;
        foreach(explode(';',file_get_contents($file)) as $sql) if(trim($sql)) db()->exec($sql);
        query('INSERT INTO migraciones(nombre) VALUES(?)',[$name]);echo "$name aplicada\n";
    }
} elseif($command==='user') {
    $email=$argv[2]??'';$role=$argv[3]??'operacion';
    if(!filter_var($email,FILTER_VALIDATE_EMAIL)||!in_array($role,['operacion','administracion'],true)) throw new InvalidArgumentException('Email o rol inválido.');
    $password=trim(stream_get_contents(STDIN));if(strlen($password)<14) throw new InvalidArgumentException('Mínimo 14 caracteres. Enviar por stdin.');
    query('INSERT INTO usuarios(nombre,email,password_hash,rol) VALUES(?,?,?,?)',[$email,$email,password_hash($password,PASSWORD_DEFAULT),$role]);echo "Usuario creado\n";
} else { echo "php bin/console.php migrate\nphp bin/console.php user EMAIL operacion|administracion < archivo_privado\n";exit(1); }
