#include "BC20.h"
#include "usart2.h"
#include "usart3.h"
#include "string.h"
#include "ctype.h"
#include "stddef.h"
#include "oled.h"
/******************************************************************************/
char *strx,*extstrx;
char atstr[BUFLEN];
int err;    //全局变量
int socketnum=0;//当前的socket号码
BC20 BC20_Status;

#define SERVERIP "192.0.2.10" /* REPLACE: your reachable private server IPv4 */
#define SERVERPORT 1001

void Clear_Buffer(void)//清空串口2缓存
{
    printf("%s",buf_uart2.buf);  //清空前打印信息
    delay_ms(300);
    buf_uart2.index=0;
    memset(buf_uart2.buf,0,BUFLEN);
}

int BC20_Init(void)
{
    int errcount = 0;
    err = 0;    //判断模块卡是否就绪最重要
    printf("start init BC20\r\n");
    u2_printf("AT\r\n");
    delay_ms(300);
    printf("%s",buf_uart2.buf);      //打印收到的串口信息
    
    strx=strstr((const char*)buf_uart2.buf,(const char*)"OK");//返回OK
    Clear_Buffer();	
    while(strx==NULL)
    {
        printf("\r\n单片机正在连接到模块...\r\n");
        OLED_ShowStr(0,4,"START NBIOT...",1);
        Clear_Buffer();	
        u2_printf("AT\r\n");
        delay_ms(300);
        strx=strstr((const char*)buf_uart2.buf,(const char*)"OK");//返回OK
    }
    
    u2_printf("AT+CIMI\r\n");//获取卡号，类似是否存在卡的意思，比较重要。
    delay_ms(300);
    strx=strstr((const char*)buf_uart2.buf,(const char*)"ERROR");//只要卡不错误 基本就成功
    if(strx==NULL)
    {
        printf("我的卡号是 : %s \r\n",&buf_uart2.buf[8]);
        OLED_ShowStr(0,4,"NB SIMCARD [OK]",1);
        Clear_Buffer();	
        delay_ms(300);
    }
    else
    {
        err = 1;
        printf("卡错误 : %s \r\n",buf_uart2.buf);
        OLED_ShowStr(0,4,"NB SIMCARD [..]",1);
        Clear_Buffer();
        delay_ms(300);
    }

    u2_printf("AT+CGATT=1\r\n");//激活网络，PDP
    delay_ms (300);
    strx=strstr((const char*)buf_uart2.buf,(const char*)"OK");//返OK
    Clear_Buffer();	
    if(strx)
    {
        Clear_Buffer();	
        printf("init PDP OK\r\n");
        delay_ms(300);
    }
    u2_printf("AT+CGATT?\r\n");//查询激活状态
    delay_ms(300);
    strx=strstr((const char*)buf_uart2.buf,(const char*)"+CGATT: 1");//返1 表明激活成功 获取到IP地址了
    Clear_Buffer();	
    errcount = 0;
    while(strx==NULL)
    {
        OLED_ShowStr(0,4,"NB Regist [...]",1);
        errcount++;
        Clear_Buffer();	
        u2_printf("AT+CGATT?\r\n");//获取激活状态
        delay_ms(300);
        strx=strstr((const char*)buf_uart2.buf,(const char*)"+CGATT: 1");//返回1,表明注网成功
        if(errcount>100)     //防止死循环
        {
            OLED_ShowStr(0,4,"NB Regist  [NO]",1);
            err=1;
            errcount = 0;
            break;
        }
    }


    u2_printf("AT+QBAND?\r\n"); //允许错误值
    delay_ms(300);
    strx=strstr((const char*)buf_uart2.buf,(const char*)"OK");//返回OK
    if(strx)
    {
        printf("========QBAND========= \r\n %s \r\n",buf_uart2.buf);

        OLED_ShowStr(0,6,(u8 *)buf_uart2.buf+13,1);
        Clear_Buffer();
        delay_ms(300);
    }

    u2_printf("AT+CSQ\r\n");//查看获取CSQ值
    delay_ms(300);
    strx=strstr((const char*)buf_uart2.buf,(const char*)"+CSQ");//返回CSQ
    if(strx)
    {
        printf("信号质量:%s\r\n",buf_uart2.buf);
        Clear_Buffer();
        delay_ms(300);
    }
    u2_printf("AT+CEREG?\r\n");
    delay_ms(300);
    strx=strstr((const char*)buf_uart2.buf,(const char*)"+CEREG: 0,1");//返回注册状态
    extstrx=strstr((const char*)buf_uart2.buf,(const char*)"+CEREG: 1,1");//返回注册状态
    Clear_Buffer();	
    errcount = 0;
    while(strx==NULL&&extstrx==NULL)//两个返回值都没有
    {
        errcount++;
        Clear_Buffer();
        u2_printf("AT+CEREG?\r\n");//判断运营商
        delay_ms(300);
        strx=strstr((const char*)buf_uart2.buf,(const char*)"+CEREG: 0,1");//返回注册状态
        extstrx=strstr((const char*)buf_uart2.buf,(const char*)"+CEREG: 1,1");//返回注册状态
        if(errcount>100)     //防止死循环
        {
            err=1;
            errcount = 0;
            break;
        }
    }
    return err;
}

void BC20_INITGNSS(void)//启动GPS
{
    int errcount = 0;
    u2_printf("AT+QGNSSC=1\r\n");//激活GPS要等待很久启动GNSS
    delay_ms(1000);delay_ms(1000);delay_ms(1000);
    Clear_Buffer();
    u2_printf("AT+QGNSSC?\r\n");//查询GPS激活情况
    delay_ms(300);
    strx=strstr((const char*)buf_uart2.buf,(const char*)"+QGNSSC: 1");//启动成功
    Clear_Buffer();
    while(strx==NULL)
    {
        errcount++;
        Clear_Buffer();
        u2_printf("AT+QGNSSC?\r\n");//查询
        delay_ms(1000);
        strx=strstr((const char*)buf_uart2.buf,(const char*)"+QGNSSC: 1");//启动成功
        if(errcount>100)     //防止死循环
        {
            errcount = 0;
            break;
        }
    }
    Clear_Buffer();
		u2_printf("AT+QGNSSAGPS=1\r\n");
    delay_ms(300);
    Clear_Buffer();
		u2_printf("AT+QGNSSDB=1\r\n");
    delay_ms(300);
    Clear_Buffer();
    u2_printf("AT+QGNSSRD=\"NMEA/RMC\"\r\n");
    delay_ms(300);
    Clear_Buffer();
		
}

void BC20_PDPACT(void)//激活场景，为连接服务器做准备
{
    int errcount = 0;
    u2_printf("AT+CGPADDR=1\r\n");//激活场景
    delay_ms(300);
    Clear_Buffer();
    u2_printf("AT+CGATT?\r\n");//激活场景
    delay_ms(300);
    strx=strstr((const char*)buf_uart2.buf,(const char*)"+CGATT: 1");//注册上网络信息
    Clear_Buffer();	
    while(strx==NULL)
    {
        errcount++;
        Clear_Buffer();
        u2_printf("AT+CGATT?\r\n");//激活场景
        delay_ms(300);
        strx=strstr((const char*)buf_uart2.buf,(const char*)"+CGATT: 1");//一定要终端入网
        if(errcount>100)     //防止死循环
        {
            errcount = 0;
            break;
        }
    }
    u2_printf("AT+QICLOSE=0\r\n");//判断连接状态，返回1就是成功
    delay_ms(300);
    Clear_Buffer();	
    printf("\r\njust close old socket\r\n");
}

void BC20_ConTCP(void)
{
    int errcount = 0;
    u2_printf("AT+CGSN=1\r\n");//TCP Socket
    delay_ms(300);
    Clear_Buffer();
    printf("socket number = %d\r\n",socketnum);
    memset(atstr,0,BUFLEN);
    OLED_ShowStr(0,4,"CONNECT TO [..]",1);
    sprintf(atstr,"AT+QIOPEN=1,%d,\"TCP\",\"%s\",%d,0,1\r\n",socketnum,SERVERIP,SERVERPORT);
    u2_printf("%s",atstr);//发送 socketIP和端口后面跟对应数据长度以及数据
    delay_ms(500);
    strx=strstr((const char*)buf_uart2.buf,(const char*)"+QIOPEN: 0,0");//返回OK
    errcount = 0;
    while(strx==NULL)
    {
        errcount++;
        strx=strstr((const char*)buf_uart2.buf,(const char*)"+QIOPEN: 0,0");//返回OK
        if(errcount>100)     //防止死循环
        {
            errcount = 0;
            break;
        }
    }
    OLED_ShowStr(0,4,"CONNECT TO [OK]",1);
    Clear_Buffer();	
}

void BC20_Senddata(uint8_t *len,uint8_t *data)
{
    int i;
    Clear_Buffer();
    memset(atstr,0,BUFLEN);
    if(strlen((char*)len)+strlen((char*)data)+24>=BUFLEN) return;
    sprintf(atstr,"AT+QISEND=%d,%s,%s\r\n",socketnum,len,data);
    u2_printf("%s",atstr);
    for(i=0;i<50;i++) {
        delay_ms(100);
        if(strstr(buf_uart2.buf,"ERROR") || strstr(buf_uart2.buf,"SEND FAIL")) break;
        if(strstr(buf_uart2.buf,"OK")) { OLED_ShowStr(0,4,"SEND TO MODULE",1); Clear_Buffer(); return; }
    }
    OLED_ShowStr(0,4,"SEND FAIL",1);
    Clear_Buffer();
    BC20_PDPACT(); BC20_ConTCP(); /* retry connection for next sample, no persistent retransmission */
}

void BC20_RECData(void)
{
    strx=strstr((const char*)buf_uart2.buf,(const char*)"+QIRD");//返回+QIRD:，表明接收到TCP服务器发回的数据
    if(strx)
    {
        delay_ms(300);
        Clear_Buffer();

    }
    memset(atstr,0,BUFLEN);
    sprintf(atstr,"AT+QIRD=%d,%d\r\n",socketnum,100);
    u2_printf("%s",atstr); //允许错误值
    delay_ms(300);
    Clear_Buffer();
}



