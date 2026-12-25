#pragma once
// Include AFTER routes(), before setup(), in E-Link main.cpp.
// Physical USB console; admin password is required when enabled.
static constexpr size_t USB_MAX_LINE = MAX_CONFIG + 2048;
static String usbLine;
static bool usbDiscard = false;
static uint32_t usbLastByte = 0;
static const char* USB_PREFIX = "ELINK/1 ";

static void usbReply(JsonDocument& out) {
    Serial.print(USB_PREFIX);
    serializeJson(out, Serial);
    Serial.println();
}
static void usbError(JsonDocument& out, const char* message) {
    out["ok"] = false;
    out["error"] = message;
    usbReply(out);
}
// Serve compressed, firmware-embedded assets in bounded chunks. Hex avoids
// additional dependencies and large allocations on small ESP32 variants.
static void usbWeb(const JsonDocument& req, JsonDocument& out) {
    String path = req["path"] | "";
    String method = req["method"] | "";
    if (cfg.adminEnabled && (!req["admin"].is<const char*>() ||
        cfg.adminPassword != req["admin"].as<String>())) {
        out["status"] = 401;
        out["body"]["error"] = "Adminpassord mangler eller er feil.";
        return;
    }
    if (method == "GET") {
        const uint8_t* bytes = nullptr; size_t total = 0;
        if (path == "/") { bytes = WEB_HTML; total = sizeof(WEB_HTML); }
        else if (path == "/style.css") { bytes = WEB_CSS; total = sizeof(WEB_CSS); }
        else if (path == "/app.js") { bytes = WEB_JS; total = sizeof(WEB_JS); }
        if (bytes) {
            size_t offset = req["offset"] | size_t(0);
            if (offset > total) { out["status"] = 416; return; }
            size_t n = (total-offset > 1024) ? 1024 : total-offset;
            static const char hex[] = "0123456789abcdef";
            String chunk;
            if (!chunk.reserve(n*2)) { out["status"] = 503; return; }
            for (size_t j=0; j<n; ++j) {
                uint8_t b = pgm_read_byte(bytes+offset+j);
                chunk += hex[b >> 4]; chunk += hex[b & 15];
            }
            out["status"] = 200; out["hex"] = chunk;
            out["total"] = total; out["offset"] = offset;
            return;
        }
    }
    for (size_t j=0; j<apiRouteCount; ++j) {
        const ApiRoute& r = apiRoutes[j];
        if (path != r.path || !((method == "GET" && r.method == HTTP_GET) ||
            (method == "POST" && r.method == HTTP_POST))) continue;
        if (method == "POST" && req["write"].as<int>() != 1) {
            out["status"] = 403; out["body"]["error"] = "Mangler E-Link forespørsel"; return;
        }
        UsbWebContext context{req["body"], out};
        usbWebContext = &context;
        r.handler();
        usbWebContext = nullptr;
        return;
    }
    out["status"] = 404; out["body"]["error"] = "Ikke funnet.";
}

static void usbProcess(const String& line) {
    if (!line.startsWith(USB_PREFIX)) return;
    JsonDocument req;
    if (deserializeJson(req, line.c_str() + strlen(USB_PREFIX))) return;
    if (!req["id"].is<const char*>() || !req["op"].is<const char*>()) return;
    String id = req["id"].as<String>();
    if (id.length() < 1 || id.length() > 64) return;
    String op = req["op"].as<String>();
    JsonDocument out;
    out["id"] = id;
    out["ok"] = true;
    if (op == "hello") {
        out["protocol"] = 1;
        out["web"] = 1;
        out["product"] = "E-Link";
        out["version"] = VERSION;
        out["chip"] = CHIP;
        out["name"] = cfg.name;
        out["adminEnabled"] = cfg.adminEnabled;
        usbReply(out);
        return;
    }
    if (op == "web") { usbWeb(req, out); usbReply(out); return; }
    if (cfg.adminEnabled && (!req["admin"].is<const char*>() ||
        cfg.adminPassword != req["admin"].as<String>())) {
        usbError(out, "Adminpassord mangler eller er feil.");
        return;
    }
    if (op == "get") {
        JsonDocument encoded;
        encodeSettings(cfg, encoded, false);
        out["config"] = encoded.as<JsonVariantConst>();
        out["ip"] = WiFi.status() == WL_CONNECTED ? WiFi.localIP().toString() : "";
        usbReply(out);
        return;
    }
    if (op == "set") {
        if (!req["config"].is<JsonObject>()) {
            usbError(out, "Forventet konfigurasjonsobjekt.");
            return;
        }
        JsonDocument d;
        d.set(req["config"].as<JsonVariantConst>());
        if (d["wifiPassword"].isNull()) d["wifiPassword"] = cfg.wifiPassword;
        if (d["adminPassword"].isNull()) d["adminPassword"] = cfg.adminPassword;
        if (d["adminEnabled"].isNull()) d["adminEnabled"] = cfg.adminEnabled;
        for (size_t j=0; j<cfg.count; ++j) {
            if (cfg.inputs[j].mode == ButtonMode::Momentary &&
                (momentaryActive[j] || (jobs && uxQueueMessagesWaiting(jobs)>0))) {
                usbError(out, "Slipp momentanknappen og vent til kommandokøen er tom.");
                return;
            }
        }
        Settings candidate;
        String error;
        if (!parseSettings(d.as<JsonVariantConst>(), candidate, error)) {
            usbError(out, error.c_str());
            return;
        }
        if (!saveConfig(candidate)) {
            usbError(out, "Lagring mislyktes (NVS eller konfigurasjonsstørrelse).");
            return;
        }
        bool reboot = candidate.ssid != cfg.ssid ||
            candidate.wifiPassword != cfg.wifiPassword || candidate.hostname != cfg.hostname;
        for (size_t j=0; j<cfg.count; ++j) pinMode(cfg.inputs[j].pin, INPUT);
        if (jobs) xQueueReset(jobs);
        cfg = candidate;
        configurePins();
        if (mdnsActive) MDNS.addServiceTxt("elink", "tcp", "name", cfg.name.c_str());
        logLine("Innstillinger lagret via USB.");
        out["restart"] = reboot;
        usbReply(out);
        if (reboot) scheduleRestart();
        return;
    }
    usbError(out, "Ukjent USB-kommando.");
}
static void pollUsbConfig() {
    if ((usbLine.length() || usbDiscard) && uint32_t(millis()-usbLastByte)>2500) {
        usbLine = ""; usbDiscard = false;
    }
    // Bounded work per loop so Wi-Fi and physical buttons remain responsive.
    for (unsigned i=0; i<256 && Serial.available(); ++i) {
        int b=Serial.read();
        if (b<0) break;
        usbLastByte=millis();
        if (b=='\n') {
            if (!usbDiscard) usbProcess(usbLine);
            usbLine=""; usbDiscard=false;
        } else if (b!='\r' && !usbDiscard) {
            if (usbLine.length()>=USB_MAX_LINE || !usbLine.concat(char(b))) {
                usbLine=""; usbDiscard=true;
            }
        }
    }
}
