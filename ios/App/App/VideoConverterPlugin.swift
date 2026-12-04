import Capacitor
import UIKit

// The Capacitor side of the video converter (VideoConverter.swift). The same contract as VideoConverterPlugin.java on Android and
// src/lib/video-converter.ts: inspect, convert, cancel and the `progress` event. The page does not know the platform.
@objc(VideoConverterPlugin)
public class VideoConverterPlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "VideoConverterPlugin"
    public let jsName = "VideoConverter"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "inspect", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "convert", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "cancel", returnType: CAPPluginReturnPromise),
    ]

    private var running: VideoConverter?

    /// The camera plugin gives a file:// address, the page may give a path or an address of the web view's file server.
    private func url(from value: String) -> URL? {
        if value.hasPrefix("/") { return URL(fileURLWithPath: value) }
        if let range = value.range(of: "/_capacitor_file_") { return URL(fileURLWithPath: String(value[range.upperBound...])) }
        return URL(string: value)
    }

    @objc func inspect(_ call: CAPPluginCall) {
        guard let value = call.getString("uri"), let url = url(from: value) else {
            call.reject("no uri", "unreadable")
            return
        }
        Task {
            do {
                let info = try await VideoConverter.inspect(url)
                var result: JSObject = [
                    "width": info.width,
                    "height": info.height,
                    "durationMs": info.durationMs,
                    "frames": info.frames,
                    "fileFps": info.fileFps,
                    "captureFps": info.captureFps,
                ]
                result["thumbnail"] = await VideoConverter.thumbnail(url)?.base64EncodedString() ?? NSNull()
                call.resolve(result)
            } catch let error as VideoConverterError {
                call.reject(error.message, error.code)
            } catch {
                call.reject("cannot read the video: \(error)", "unreadable")
            }
        }
    }

    /// Converts to Documents/media-queue/{id}.file, where the upload queue looks (`Directory.Data` is Documents on iOS).
    @objc func convert(_ call: CAPPluginCall) {
        guard let value = call.getString("uri"), let input = url(from: value), let id = call.getString("id"),
              let height = call.getInt("height"), let bitrate = call.getInt("bitrate"), let keyframeSeconds = call.getDouble("keyframeSeconds") else {
            call.reject("missing options", "conversion_failed")
            return
        }
        if running != nil {
            call.reject("another video is being converted", "busy")
            return
        }
        guard let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first else {
            call.reject("no folder for the video", "conversion_failed")
            return
        }
        let output = documents.appendingPathComponent("media-queue").appendingPathComponent("\(id).file")
        let converter = VideoConverter()
        running = converter
        setIdleTimer(disabled: true)
        var lastEvent = Date.distantPast
        Task {
            defer {
                self.running = nil
                self.setIdleTimer(disabled: false)
            }
            do {
                let result = try await converter.convert(
                    input: input,
                    output: output,
                    height: height,
                    bitrate: bitrate,
                    speed: call.getDouble("speed") ?? 1,
                    keyframeSeconds: keyframeSeconds
                ) { [weak self] percent in
                    // not more than four events a second
                    let now = Date()
                    if now.timeIntervalSince(lastEvent) < 0.25 { return }
                    lastEvent = now
                    self?.notifyListeners("progress", data: ["percent": percent])
                }
                call.resolve([
                    "bytes": result.bytes,
                    "durationMs": result.durationMs,
                    "frames": result.frames,
                    "convertMs": result.convertMs,
                ])
            } catch let error as VideoConverterError {
                call.reject(error.message, error.code)
            } catch {
                call.reject("conversion failed: \(error)", "conversion_failed")
            }
        }
    }

    @objc func cancel(_ call: CAPPluginCall) {
        running?.cancel()
        call.resolve()
    }

    private func setIdleTimer(disabled: Bool) {
        DispatchQueue.main.async { UIApplication.shared.isIdleTimerDisabled = disabled }
    }
}
