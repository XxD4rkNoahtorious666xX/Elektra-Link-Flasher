#pragma once
// Include before authorized(), after globals. Only the Arduino loop accesses
// this context; requests never run in parallel with the normal WebServer.
struct UsbWebContext {
    JsonVariantConst body;
    JsonDocument& reply;
};
static UsbWebContext* usbWebContext = nullptr;
struct ApiRoute {
    const char* path;
    HTTPMethod method;
    void (*handler)();
};
static ApiRoute apiRoutes[8];
static size_t apiRouteCount = 0;
static void registerApi(const char* path, HTTPMethod method, void (*handler)()) {
    web.on(path, method, handler);
    if (apiRouteCount < sizeof(apiRoutes)/sizeof(apiRoutes[0]))
        apiRoutes[apiRouteCount++] = {path, method, handler};
}
