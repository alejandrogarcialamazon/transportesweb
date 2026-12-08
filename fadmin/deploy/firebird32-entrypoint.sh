#!/bin/sh
set -eu
# The security database is unique to this isolated importer, with no published TCP port.
if [ ! -f /firebird/security2.fdb ]; then
 cp /opt/firebird/security2.fdb /firebird/security2.fdb
 chown 84:84 /firebird/security2.fdb
fi
rm -f /opt/firebird/security2.fdb
ln -s /firebird/security2.fdb /opt/firebird/security2.fdb
if ! /opt/firebird/bin/gsec -user SYSDBA -password "$ISC_PASSWORD" -display SYSDBA >/dev/null 2>&1; then
 /opt/firebird/bin/gsec -user SYSDBA -password masterkey -modify SYSDBA -pw "$ISC_PASSWORD" >/dev/null 2>&1
fi
exec gosu 84:84 /opt/firebird/bin/fb_smp_server
