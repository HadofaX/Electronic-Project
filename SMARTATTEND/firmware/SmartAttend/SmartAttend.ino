#include <WiFi.h>
#include <HTTPClient.h>
#include <SPI.h>
#include <MFRC522.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

#define RFID_SS 9
#define RFID_RST 13
#define RFID_SCK 10
#define RFID_MISO 12
#define RFID_MOSI 11
#define LCD_SDA 15
#define LCD_SCL 16
#define GREEN_LED 17
#define RED_LED 18
#define BUZZER 8

const char* WIFI_SSID = "YOUR_WIFI_NAME";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* GOOGLE_SCRIPT_URL = "YOUR_DEPLOYED_WEB_APP_URL";

// DEMO ONLY: replace with real UIDs read from your cards.
const char* UID_ST001 = "A1B2C3D4";
const char* UID_ST002 = "11223344";

MFRC522 rfid(RFID_SS, RFID_RST);
LiquidCrystal_I2C lcd(0x16, 16, 2);
String lastUid = "";
unsigned long lastScan = 0;

String readUid() {
  String s="";
  for (byte i=0;i<rfid.uid.size;i++) {
    if (rfid.uid.uidByte[i]<0x10) s+="0";
    s+=String(rfid.uid.uidByte[i],HEX);
  }
  s.toUpperCase(); return s;
}
void signalResult(bool ok, String a, String b) {
  lcd.clear(); lcd.setCursor(0,0); lcd.print(a.substring(0,16));
  lcd.setCursor(0,1); lcd.print(b.substring(0,16));
  digitalWrite(GREEN_LED,ok); digitalWrite(RED_LED,!ok);
  digitalWrite(BUZZER,HIGH); delay(ok?120:450); digitalWrite(BUZZER,LOW);
  delay(800); digitalWrite(GREEN_LED,LOW); digitalWrite(RED_LED,LOW);
}
void uploadAttendance(String uid,String id,String name) {
  if (WiFi.status()!=WL_CONNECTED) {
    signalResult(false,"WiFi Offline","Not uploaded"); return;
  }
  HTTPClient http; http.begin(GOOGLE_SCRIPT_URL);
  http.addHeader("Content-Type","application/json");
  String body="{\"uid\":\""+uid+"\",\"studentId\":\""+id+"\",\"name\":\""+name+"\"}";
  int code=http.POST(body); String response=http.getString(); http.end();
  Serial.printf("HTTP %d: %s\n",code,response.c_str());
  if (code>=200 && code<300 && response.indexOf("\"success\":true")>=0)
    signalResult(true,"Attendance OK",name);
  else if (response.indexOf("DUPLICATE")>=0)
    signalResult(true,"Already Marked",name);
  else signalResult(false,"Upload Failed","Check Network");
}
void setup() {
  Serial.begin(115200);
  pinMode(GREEN_LED,OUTPUT); pinMode(RED_LED,OUTPUT); pinMode(BUZZER,OUTPUT);
  Wire.begin(LCD_SDA,LCD_SCL); lcd.init(); lcd.backlight();
  lcd.print("SmartAttend");
  SPI.begin(RFID_SCK,RFID_MISO,RFID_MOSI,RFID_SS); rfid.PCD_Init();
  WiFi.begin(WIFI_SSID,WIFI_PASSWORD);
  lcd.clear(); lcd.print("Connecting WiFi");
  unsigned long t=millis();
  while(WiFi.status()!=WL_CONNECTED && millis()-t<15000) delay(300);
  lcd.clear(); lcd.print(WiFi.status()==WL_CONNECTED?"WiFi Connected":"WiFi Offline");
  delay(1000); lcd.clear(); lcd.print("Scan RFID Card");
}
void loop() {
  if (!rfid.PICC_IsNewCardPresent() || !rfid.PICC_ReadCardSerial()) return;
  String uid=readUid(); Serial.println("UID: "+uid);
  if(uid==lastUid && millis()-lastScan<3000) {
    rfid.PICC_HaltA(); rfid.PCD_StopCrypto1(); return;
  }
  lastUid=uid; lastScan=millis();
  String id="",name="";
  if(uid==UID_ST001){id="ST001";name="Student 001";}
  else if(uid==UID_ST002){id="ST002";name="Student 002";}
  if(id=="") signalResult(false,"Unknown Card","Access Denied");
  else uploadAttendance(uid,id,name);
  rfid.PICC_HaltA(); rfid.PCD_StopCrypto1(); delay(400);
}
