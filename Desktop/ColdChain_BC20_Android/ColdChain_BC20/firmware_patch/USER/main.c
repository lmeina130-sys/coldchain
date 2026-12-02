/* Replacement for USER/main.c. Save original first. Keil ARMCC C99 not required. */
#include "sys.h"
#include "delay.h"
#include "usart.h"
#include "usart2.h"
#include "usart3.h"
#include "dht11.h"
#include "oled.h"
#include "BC20.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
/* Use a unique non-secret ID per board, instead of exposing IMSI. */
#define DEVICE_NUMBER "CC_001"
#define DEVICE_KEY "demo-device-key"
static u8 temp, humi;
static unsigned long packet_id = 0;

/* Convert NMEA ddmm.mmmm / dddmm.mmmm to signed decimal degrees.
 * Use fixed-point output so no floating-point printf support is needed. */
static int coordinate(const char *s, char hemi, int latitude, char *out)
{
    double raw, minutes, value;
    long degrees, micro;
    char *end;
    if (!s[0] || (latitude ? (hemi!='N' && hemi!='S') : (hemi!='E' && hemi!='W'))) return 0;
    raw = strtod(s, &end);
    if (*end || !(raw >= 0.0 && raw <= 18000.0)) return 0;
    degrees=(long)(raw/100.0); minutes=raw-degrees*100.0;
    if (!(minutes>=0 && minutes<60)) return 0;
    value=degrees+minutes/60.0;
    if (value>(latitude?90.0:180.0)) return 0;
    micro=(long)(value*1000000.0+0.5);
    sprintf(out,"%s%ld.%06ld",(hemi=='S'||hemi=='W')?"-":"",micro/1000000,micro%1000000);
    return 1;
}
static int parse_rmc(const char *buf, char *lat, char *lon)
{
    const char *start = strstr(buf,"$GNRMC,");
    char copy[128], *fields[7], *p, *next;
    unsigned int n=0, i=0;
    if (!start) start=strstr(buf,"$GPRMC,");
    if (!start) return 0;
    while(start[n] && start[n]!='\r' && start[n]!='\n' && n<sizeof(copy)-1) {copy[n]=start[n];n++;}
    copy[n]='\0'; p=copy;
    for(i=0;i<7;i++) {
        fields[i]=p;
        next=strchr(p,',');
        if(!next) return 0;
        *next='\0'; p=next+1;
    }
    if(strcmp(fields[2],"A")!=0 || strlen(fields[4])!=1 || strlen(fields[6])!=1) return 0;
    return coordinate(fields[3],fields[4][0],1,lat) && coordinate(fields[5],fields[6][0],0,lon);
}
int main(void)
{
    char lat[24], lon[24], payload[200], lenstr[12];
    int n;
    SystemInit(); delay_init(); NVIC_PriorityGroupConfig(NVIC_PriorityGroup_2);
    usart_init(115200); usart2_init(115200); usart3_init(9600);
    I2C_Configuration(); OLED_Init(); OLED_Fill(0x00);
    OLED_ShowStr(0,0,"Temp:   Humi:  %",2);
    if(strlen(DEVICE_NUMBER)>48 || strlen(DEVICE_KEY)>48 || !strlen(DEVICE_NUMBER) || !strlen(DEVICE_KEY)) {printf("Invalid device configuration\r\n");while(1)delay_ms(1000);}
    while(DHT11_Init()) { OLED_ShowStr(0,2,"DHT11 error",1); delay_ms(1000); }
    while(BC20_Init());
    BC20_INITGNSS(); BC20_PDPACT(); BC20_ConTCP();
    while(1) {
        if(DHT11_Read_Data(&temp,&humi)!=0) {printf("DHT11 read error\r\n");delay_ms(2000);continue;}
        OLED_ShowSZ(40,0,temp/10+16); OLED_ShowSZ(48,0,temp%10+16);
        OLED_ShowSZ(104,0,humi/10+16); OLED_ShowSZ(112,0,humi%10+16);
        Clear_Buffer(); u2_printf("AT+QGNSSRD=\"NMEA/RMC\"\r\n"); delay_ms(2000);
        lat[0]=lon[0]='\0';
        if(!parse_rmc(buf_uart2.buf,lat,lon)) lat[0]=lon[0]='\0';
        Clear_Buffer();
        n=sprintf(payload,"latitude=%s&longitude=%s&TEMP=%u&HUMI=%u&ID=%lu&number=%s&key=%s&end=1",lat,lon,(unsigned int)temp,(unsigned int)humi,packet_id,DEVICE_NUMBER,DEVICE_KEY);
        if(n>0 && n<(int)sizeof(payload)) {
            sprintf(lenstr,"%d",n);
            /* BC20_Senddata expects a string length, not a cast integer pointer. */
            BC20_Senddata((u8 *)lenstr,(u8 *)payload);
            packet_id++;
            printf("packet %lu attempted (not server ACK)\r\n",packet_id-1);
        }
        delay_ms(1000);
    }
}
