// ============================================
// SMART OPTIX - DECENTRALIZED LOGISTICS SYSTEM
// Vehicle Node - Complete Code
// ============================================

#include <Arduino.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <esp_now.h>
#include <WiFi.h>

// ============ CONFIGURATION ============
// Vehicle number: 1, 2 or 3. Set per board by the PlatformIO environment
// (pio run -e vehicle2 ...); the default below is used otherwise.
#ifndef VEHICLE_ID
#define VEHICLE_ID 1
#endif

// MAC addresses of the other vehicles (printed on the serial monitor at boot).
// Left at FF:FF:FF:FF:FF:FF, messages are sent to the ESP-NOW broadcast address,
// which also works for a three-board demo.
uint8_t vehicle2_MAC[] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}; // Vehicle 2 MAC
uint8_t vehicle3_MAC[] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}; // Vehicle 3 MAC

// LCD Configuration (use 0x3F if 0x27 doesn't work)
#define LCD_ADDRESS 0x27
#define LCD_COLS 16
#define LCD_ROWS 2

// Auction Configuration
#define AUCTION_INTERVAL 10000  // 10 seconds between auctions
#define BID_MIN 10              // Minimum bid value
#define BID_MAX 50              // Maximum bid value
#define FAIRNESS_FACTOR 2.5     // Penalty per completed task
#define BID_TIMEOUT_MS 3000     // Decide with the bids received so far after this delay

// Pin Definitions
#define BUILTIN_LED 2           // ESP32 built-in LED

// ============ GLOBAL VARIABLES ============
LiquidCrystal_I2C lcd(LCD_ADDRESS, LCD_COLS, LCD_ROWS);

enum State { IDLE, BIDDING, WAITING, WINNER, LOSER, RESET };
State currentState = IDLE;

// Vehicle data
int tasksCompleted = 0;
float myBid = 0.0;
float allBids[3] = {999.0, 999.0, 999.0};  // Bids from all vehicles
unsigned long lastAuctionTime = 0;
unsigned long auctionStartTime = 0;
bool auctionInProgress = false;

// ESP-NOW message structure
typedef struct struct_message {
    int senderID;
    float bid;
    char messageType[20];  // "BID", "WINNER", "RESET"
} struct_message;

struct_message outgoingMsg;
struct_message incomingMsg;

// ============ FUNCTION DECLARATIONS (ADD THIS SECTION!) ============
void setupESP_NOW();
void updateDisplay();
void onDataSent(const uint8_t *mac_addr, esp_now_send_status_t status);
void onDataReceived(const uint8_t *mac_addr, const uint8_t *data, int len);
void startAuction();
void checkAuctionResults();
void announceWinner(int winnerID);
void resetAuction();
void blinkLED(int times, int delayMs);
// ====================================================================

// ============================================
// SETUP FUNCTION
// ============================================
void setup() {
  // Initialize Serial
  Serial.begin(115200);
  delay(1000);
  
  Serial.println("\n=======================================");
  Serial.print("SmartOptix Vehicle ");
  Serial.println(VEHICLE_ID);
  Serial.println("=======================================");
  
  // Initialize LED
  pinMode(BUILTIN_LED, OUTPUT);
  digitalWrite(BUILTIN_LED, LOW);
  
  // Initialize LCD
  lcd.init();
  lcd.backlight();
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("SmartOptix V");
  lcd.print(VEHICLE_ID);
  lcd.setCursor(0, 1);
  lcd.print("Initializing...");
  
  // Print MAC Address
  Serial.print("MAC Address: ");
  Serial.println(WiFi.macAddress());
  
  // Initialize ESP-NOW
  setupESP_NOW();
  
  // Random seed
  randomSeed(analogRead(0));
  
  // Initial delay
  delay(2000);
  
  // Start first auction in 5 seconds
  lastAuctionTime = millis() - AUCTION_INTERVAL + 5000;
  
  // Update display
  updateDisplay();
  
  Serial.println("Setup complete. Waiting for auctions...");
}

// ============================================
// ESP-NOW SETUP
// ============================================
void setupESP_NOW() {
  // Set device as WiFi Station
  WiFi.mode(WIFI_STA);
  
  // Initialize ESP-NOW
  if (esp_now_init() != ESP_OK) {
    Serial.println("Error initializing ESP-NOW");
    lcd.clear();
    lcd.print("ESP-NOW FAIL");
    delay(2000);
    return;
  }
  
  // Register callbacks
  esp_now_register_send_cb(onDataSent);
  esp_now_register_recv_cb(onDataReceived);
  
  // Register peers (other vehicles)
  esp_now_peer_info_t peerInfo;
  memset(&peerInfo, 0, sizeof(peerInfo));  // unused fields must be zero
  peerInfo.channel = 0;
  peerInfo.encrypt = false;
  
  // Register Vehicle 2
  if (VEHICLE_ID != 2) {
    memcpy(peerInfo.peer_addr, vehicle2_MAC, 6);
    if (esp_now_add_peer(&peerInfo) != ESP_OK) {
      Serial.println("Failed to add Vehicle 2");
    } else {
      Serial.println("Vehicle 2 registered");
    }
  }
  
  // Register Vehicle 3
  if (VEHICLE_ID != 3) {
    memcpy(peerInfo.peer_addr, vehicle3_MAC, 6);
    if (esp_now_add_peer(&peerInfo) != ESP_OK) {
      Serial.println("Failed to add Vehicle 3");
    } else {
      Serial.println("Vehicle 3 registered");
    }
  }
  
  Serial.println("ESP-NOW initialized successfully");
}

// ============================================
// MAIN LOOP
// ============================================
void loop() {
  unsigned long currentTime = millis();
  
  // Automatic auction every AUCTION_INTERVAL
  if (currentState == IDLE && 
      (currentTime - lastAuctionTime) >= AUCTION_INTERVAL) {
    startAuction();
    lastAuctionTime = currentTime;
  }
  
  // State machine
  switch(currentState) {
    case IDLE:
      // Just waiting for next auction
      break;
      
    case BIDDING:
      // Bid sent, now waiting for responses
      currentState = WAITING;
      break;
      
    case WAITING:
      // Check if we have all bids
      checkAuctionResults();
      break;
      
    case WINNER:
      // Winner state lasts 3 seconds
      delay(3000);
      resetAuction();
      break;
      
    case LOSER:
      // Loser state lasts 3 seconds
      delay(3000);
      resetAuction();
      break;
      
    case RESET:
      // Reset to IDLE
      currentState = IDLE;
      updateDisplay();
      break;
  }
  
  // Small delay to prevent watchdog
  delay(10);
}

// ============================================
// AUCTION FUNCTIONS
// ============================================
void startAuction() {
  Serial.println("\n=== NEW AUCTION STARTED ===");
  currentState = BIDDING;
  auctionInProgress = true;
  auctionStartTime = millis();
  
  // Calculate bid based on:
  // 1. Random base bid
  // 2. Fairness penalty for tasks already completed
  myBid = random(BID_MIN, BID_MAX) + (tasksCompleted * FAIRNESS_FACTOR);
  
  // Store my own bid
  allBids[VEHICLE_ID - 1] = myBid;
  
  // Prepare message
  outgoingMsg.senderID = VEHICLE_ID;
  outgoingMsg.bid = myBid;
  strcpy(outgoingMsg.messageType, "BID");
  
  // Send bid to other vehicles
  Serial.print("My bid: ");
  Serial.println(myBid);
  
  // Send to Vehicle 2
  if (VEHICLE_ID != 2) {
    esp_now_send(vehicle2_MAC, (uint8_t *) &outgoingMsg, sizeof(outgoingMsg));
  }
  
  // Send to Vehicle 3
  if (VEHICLE_ID != 3) {
    esp_now_send(vehicle3_MAC, (uint8_t *) &outgoingMsg, sizeof(outgoingMsg));
  }
  
  updateDisplay();
}

void checkAuctionResults() {
  // Check if we have bids from all 3 vehicles
  int bidsReceived = 0;
  for (int i = 0; i < 3; i++) {
    if (allBids[i] <= 900.0) {  // 999 = still waiting for this bid
      bidsReceived++;
    }
  }
  bool allBidsReceived = (bidsReceived == 3);

  // A lost ESP-NOW packet used to leave the node in WAITING forever.
  // After BID_TIMEOUT_MS the auction is decided with the bids received so far.
  bool timedOut = (millis() - auctionStartTime) >= BID_TIMEOUT_MS;

  if ((allBidsReceived || timedOut) && auctionInProgress) {
    auctionInProgress = false;
    if (!allBidsReceived) {
      Serial.print("Bid timeout: deciding with ");
      Serial.print(bidsReceived);
      Serial.println("/3 bids");
    }

    // Find winner (lowest bid wins, ties go to the lowest vehicle ID)
    float minBid = 1000.0;
    int winnerID = 0;

    for (int i = 0; i < 3; i++) {
      if (allBids[i] > 900.0) continue;  // no bid from this vehicle
      if (allBids[i] < minBid) {
        minBid = allBids[i];
        winnerID = i + 1;  // Convert index to Vehicle ID
      }
    }
    
    // Display results
    Serial.println("\n=== AUCTION RESULTS ===");
    Serial.print("Vehicle 1 bid: ");
    Serial.println(allBids[0]);
    Serial.print("Vehicle 2 bid: ");
    Serial.println(allBids[1]);
    Serial.print("Vehicle 3 bid: ");
    Serial.println(allBids[2]);
    Serial.print("Winner: Vehicle ");
    Serial.println(winnerID);
    
    // Determine if I won
    if (winnerID == VEHICLE_ID) {
      currentState = WINNER;
      tasksCompleted++;
      Serial.println("I WON THE AUCTION!");
      digitalWrite(BUILTIN_LED, HIGH);  // LED on for winner
    } else {
      currentState = LOSER;
      Serial.println("I lost this auction");
      digitalWrite(BUILTIN_LED, LOW);   // LED off for loser
    }
    
    updateDisplay();
    
    // Send winner announcement
    announceWinner(winnerID);
  }
}

void announceWinner(int winnerID) {
  outgoingMsg.senderID = VEHICLE_ID;
  outgoingMsg.bid = 0.0;
  strcpy(outgoingMsg.messageType, "WINNER");
  outgoingMsg.bid = (float)winnerID;  // Reusing bid field for winner ID
  
  // Broadcast winner
  if (VEHICLE_ID != 2) {
    esp_now_send(vehicle2_MAC, (uint8_t *) &outgoingMsg, sizeof(outgoingMsg));
  }
  if (VEHICLE_ID != 3) {
    esp_now_send(vehicle3_MAC, (uint8_t *) &outgoingMsg, sizeof(outgoingMsg));
  }
}

void resetAuction() {
  // Reset all bids
  for (int i = 0; i < 3; i++) {
    allBids[i] = 999.0;
  }
  
  currentState = RESET;
  digitalWrite(BUILTIN_LED, LOW);
}

// ============================================
// DISPLAY FUNCTIONS
// ============================================
void updateDisplay() {
  lcd.clear();
  
  // Line 1: Vehicle ID and State
  lcd.setCursor(0, 0);
  lcd.print("V");
  lcd.print(VEHICLE_ID);
  lcd.print(": ");
  
  switch(currentState) {
    case IDLE:
      lcd.print("IDLE      ");
      break;
    case BIDDING:
      lcd.print("BIDDING   ");
      break;
    case WAITING:
      lcd.print("WAITING   ");
      break;
    case WINNER:
      lcd.print("WINNER!   ");
      break;
    case LOSER:
      lcd.print("LOSER     ");
      break;
    case RESET:
      lcd.print("RESET     ");
      break;
  }
  
  // Line 2: Details
  lcd.setCursor(0, 1);
  
  if (currentState == BIDDING || currentState == WAITING) {
    lcd.print("Bid: ");
    lcd.print(myBid, 1);
    lcd.print("    ");
  } else {
    lcd.print("Tasks: ");
    lcd.print(tasksCompleted);
    lcd.print("    ");
  }
}

// ============================================
// ESP-NOW CALLBACKS
// ============================================
void onDataSent(const uint8_t *mac_addr, esp_now_send_status_t status) {
  // Optional: Can log send status
}

void onDataReceived(const uint8_t *mac_addr, const uint8_t *data, int len) {
  // Ignore packets that are not a struct_message (avoids reading past the buffer)
  if (len != (int)sizeof(incomingMsg)) {
    return;
  }
  memcpy(&incomingMsg, data, sizeof(incomingMsg));
  incomingMsg.messageType[sizeof(incomingMsg.messageType) - 1] = '\0';
  
  int senderID = incomingMsg.senderID;
  
  if (strcmp(incomingMsg.messageType, "BID") == 0) {
    // Received a bid
    float bid = incomingMsg.bid;
    
    if (senderID >= 1 && senderID <= 3) {
      allBids[senderID - 1] = bid;
      Serial.print("Received bid from V");
      Serial.print(senderID);
      Serial.print(": ");
      Serial.println(bid);
    }
    
  } else if (strcmp(incomingMsg.messageType, "WINNER") == 0) {
    // Winner announcement
    int winnerID = (int)incomingMsg.bid;
    Serial.print("Vehicle ");
    Serial.print(winnerID);
    Serial.println(" announced as winner");
    
    // If I haven't determined winner yet, use this info
    if (auctionInProgress) {
      auctionInProgress = false;
      if (winnerID == VEHICLE_ID) {
        currentState = WINNER;
        tasksCompleted++;
        digitalWrite(BUILTIN_LED, HIGH);
      } else {
        currentState = LOSER;
        digitalWrite(BUILTIN_LED, LOW);
      }
      updateDisplay();
    }
  }
}

// ============================================
// UTILITY FUNCTIONS
// ============================================
void blinkLED(int times, int delayMs) {
  for (int i = 0; i < times; i++) {
    digitalWrite(BUILTIN_LED, HIGH);
    delay(delayMs);
    digitalWrite(BUILTIN_LED, LOW);
    delay(delayMs);
  }
}