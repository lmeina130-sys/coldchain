"""Optional pure-C parser test, needs gcc; does not compile STM32 firmware."""
from pathlib import Path
import subprocess, tempfile
src=(Path(__file__).resolve().parents[1]/'firmware_patch/USER/main.c').read_text()
code='#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <assert.h>\n'+src[src.index('static int coordinate'):src.index('int main(void)')]+r'''
int main(void) {
 char a[24],b[24];
 assert(parse_rmc("$GNRMC,123519.00,A,4807.038,N,01131.000,E,0,0,010100,,,A*00\r\n",a,b));
 assert(!strcmp(a,"48.117300") && !strcmp(b,"11.516667"));
 assert(parse_rmc("$GPRMC,123519,A,3450.000,S,05830.000,W,0,0,010100,,,A*00",a,b));
 assert(!strcmp(a,"-34.833333") && !strcmp(b,"-58.500000"));
 assert(!parse_rmc("$GNRMC,123519,V,,,,,0,0,010100,,,N*00",a,b));
 assert(!parse_rmc("$GNRMC,123519,A,4860.000,N,01131.000,E,0,0,010100,,,A*00",a,b));
 assert(!parse_rmc("$GNRMC,123519,A,4807.038,N,18131.000,E,0,0,010100,,,A*00",a,b));
 puts("RMC host parser: 5 assertions groups passed (NMEA status/format; checksum not validated)");return 0;
}
'''
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'test.c';exe=Path(d)/'test';p.write_text(code);subprocess.run(['gcc','-std=c90','-Wall','-Wextra','-Werror',str(p),'-o',str(exe)],check=True);subprocess.run([str(exe)],check=True)
