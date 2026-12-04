import AVFoundation
import CoreImage
import ImageIO

// The video converter of the iPhone app (specs/plans/2026-12-04-video-ios.md). It does what VideoConverterPlugin.java does on
// Android: 720p H.264 without audio, no B-frames, one output frame for every input frame, a keyframe every 10 frames, no location.
// The rules (size, bitrate, speed) come from src/lib/video-plan.ts through the plugin; nothing is decided here.
//
// This file imports no Capacitor and no UIKit, so the macOS job in CI (ios/video-check/) can compile it alone and check its output.

struct VideoInfo {
    /// As the video is shown (rotation applied).
    var width: Int
    var height: Int
    var durationMs: Double
    var frames: Int
    var fileFps: Double
    /// 0 in version 1: the iPhone's slow motion is not read yet.
    var captureFps: Double
}

struct ConvertResult {
    var bytes: Int
    var durationMs: Double
    var frames: Int
    var convertMs: Int
}

enum VideoConverterError: Error {
    case unreadable(String)
    case cancelled
    case failed(String)

    /// The `code` of the rejection the page sees (ConvertErrorCode in src/lib/video-converter.ts).
    var code: String {
        switch self {
        case .unreadable: return "unreadable"
        case .cancelled: return "cancelled"
        case .failed: return "conversion_failed"
        }
    }

    var message: String {
        switch self {
        case .unreadable(let m): return "cannot read the video: \(m)"
        case .cancelled: return "cancelled"
        case .failed(let m): return "conversion failed: \(m)"
        }
    }
}

private struct Source {
    let asset: AVURLAsset
    let track: AVAssetTrack
    let duration: CMTime
    let shown: CGSize
    let transform: CGAffineTransform
    let nominalFps: Double
}

/// The AVFoundation objects of one conversion. They are used by the pump queue only (and cancelled from outside, which they allow).
private struct Pump: @unchecked Sendable {
    let reader: AVAssetReader
    let readerOutput: AVAssetReaderTrackOutput
    let writer: AVAssetWriter
    let writerInput: AVAssetWriterInput
    let adaptor: AVAssetWriterInputPixelBufferAdaptor
}

private enum ConvertStep {
    case more
    case finished
    case failed(Error)
}

private func evenNumber(_ value: Double) -> Int {
    max(2, Int((value / 2).rounded()) * 2)
}

/// The orientation that turns the picture upright, from the track's transform (the four turns an iPhone writes).
private func orientation(of t: CGAffineTransform) -> CGImagePropertyOrientation {
    switch (Int(t.a.rounded()), Int(t.b.rounded()), Int(t.c.rounded()), Int(t.d.rounded())) {
    case (0, 1, -1, 0): return .right
    case (0, -1, 1, 0): return .left
    case (-1, 0, 0, -1): return .down
    default: return .up
    }
}

private func open(_ url: URL) async throws -> Source {
    let asset = AVURLAsset(url: url)
    do {
        guard let track = try await asset.loadTracks(withMediaType: .video).first else { throw VideoConverterError.unreadable("no video track") }
        let duration = try await asset.load(.duration)
        let natural = try await track.load(.naturalSize)
        let transform = try await track.load(.preferredTransform)
        let fps = try await track.load(.nominalFrameRate)
        let rect = CGRect(origin: .zero, size: natural).applying(transform)
        let shown = CGSize(width: abs(rect.width), height: abs(rect.height))
        guard shown.width > 0, shown.height > 0, duration.seconds > 0 else { throw VideoConverterError.unreadable("empty video") }
        return Source(asset: asset, track: track, duration: duration, shown: shown, transform: transform, nominalFps: Double(fps))
    } catch let error as VideoConverterError {
        throw error
    } catch {
        throw VideoConverterError.unreadable("\(error)")
    }
}

final class VideoConverter: @unchecked Sendable {
    private let lock = NSLock()
    private var reader: AVAssetReader?
    private var writer: AVAssetWriter?
    private var finish: ((Result<ConvertResult, Error>) -> Void)?
    private var ended = false

    private func hold(_ reader: AVAssetReader?, _ writer: AVAssetWriter?) {
        lock.lock()
        self.reader = reader
        self.writer = writer
        lock.unlock()
    }

    private func arm(_ finish: ((Result<ConvertResult, Error>) -> Void)?) {
        lock.lock()
        self.finish = finish
        if finish != nil { ended = false }
        lock.unlock()
    }

    /// True for the first caller only: the conversion ends once, by success, failure or cancel.
    private func claimEnd() -> Bool {
        lock.lock()
        defer { lock.unlock() }
        if ended { return false }
        ended = true
        finish = nil
        return true
    }

    // MARK: inspect

    /// What the file says about itself. The frames are counted from the file's samples without decoding them (fast).
    static func inspect(_ url: URL) async throws -> VideoInfo {
        let source = try await open(url)
        var frames = 0
        do {
            let reader = try AVAssetReader(asset: source.asset)
            let output = AVAssetReaderTrackOutput(track: source.track, outputSettings: nil)
            guard reader.canAdd(output) else { throw VideoConverterError.unreadable("cannot read the track") }
            reader.add(output)
            guard reader.startReading() else { throw VideoConverterError.unreadable("\(reader.error?.localizedDescription ?? "cannot start reading")") }
            while let sample = output.copyNextSampleBuffer() {
                frames += CMSampleBufferGetNumSamples(sample)
            }
            if reader.status == .failed { throw VideoConverterError.unreadable("\(reader.error?.localizedDescription ?? "read error")") }
        } catch let error as VideoConverterError {
            throw error
        } catch {
            throw VideoConverterError.unreadable("\(error)")
        }
        let durationMs = source.duration.seconds * 1000
        return VideoInfo(
            width: Int(source.shown.width.rounded()),
            height: Int(source.shown.height.rounded()),
            durationMs: durationMs,
            frames: frames,
            fileFps: durationMs > 0 ? Double(frames) * 1000 / durationMs : 0,
            captureFps: 0
        )
    }

    /// The first frame as a small JPEG, upright, or nil.
    static func thumbnail(_ url: URL, longSide: CGFloat = 320) async -> Data? {
        let generator = AVAssetImageGenerator(asset: AVURLAsset(url: url))
        generator.appliesPreferredTrackTransform = true
        generator.maximumSize = CGSize(width: longSide, height: longSide)
        generator.requestedTimeToleranceBefore = .positiveInfinity
        generator.requestedTimeToleranceAfter = .positiveInfinity
        let image: CGImage
        if #available(iOS 16, macOS 13, *) {
            guard let made = try? await generator.image(at: .zero).image else { return nil }
            image = made
        } else {
            guard let made = try? generator.copyCGImage(at: .zero, actualTime: nil) else { return nil }
            image = made
        }
        let data = NSMutableData()
        guard let destination = CGImageDestinationCreateWithData(data, "public.jpeg" as CFString, 1, nil) else { return nil }
        CGImageDestinationAddImage(destination, image, [kCGImageDestinationLossyCompressionQuality: 0.8] as CFDictionary)
        return CGImageDestinationFinalize(destination) ? data as Data : nil
    }

    // MARK: convert

    /// Converts `input` to `output`. `height` is the height of the result as shown, `bitrate` counts against the source's timeline
    /// (so the real bitrate is `bitrate * speed`), `speed` retimes the frames (1 unless slow motion), `progress` gets 0 to 100.
    func convert(
        input: URL,
        output: URL,
        height: Int,
        bitrate: Int,
        speed: Double,
        keyframeSeconds: Double,
        progress: @escaping @Sendable (Double) -> Void
    ) async throws -> ConvertResult {
        let started = Date()
        let source = try await open(input)
        let outHeight = evenNumber(Double(height))
        let outWidth = evenNumber(source.shown.width * Double(outHeight) / source.shown.height)
        let sourceFps = source.nominalFps > 0 ? source.nominalFps : 30
        // The writer sees the real timeline, so the interval is a plain frame count: the plan's seconds times the file's rate.
        let keyframeEvery = max(1, Int((keyframeSeconds * sourceFps).rounded()))
        let speed = speed > 0 ? speed : 1

        do {
            try FileManager.default.createDirectory(at: output.deletingLastPathComponent(), withIntermediateDirectories: true)
            if FileManager.default.fileExists(atPath: output.path) { try FileManager.default.removeItem(at: output) }
        } catch {
            throw VideoConverterError.failed("\(error)")
        }

        let reader: AVAssetReader
        let writer: AVAssetWriter
        do {
            reader = try AVAssetReader(asset: source.asset)
            writer = try AVAssetWriter(outputURL: output, fileType: .mp4)
        } catch {
            throw VideoConverterError.failed("\(error)")
        }
        let readerOutput = AVAssetReaderTrackOutput(track: source.track, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
        readerOutput.alwaysCopiesSampleData = false
        let settings: [String: Any] = [
            AVVideoCodecKey: AVVideoCodecType.h264,
            AVVideoWidthKey: outWidth,
            AVVideoHeightKey: outHeight,
            AVVideoCompressionPropertiesKey: [
                AVVideoAverageBitRateKey: Int(Double(bitrate) * speed),
                AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel,
                AVVideoMaxKeyFrameIntervalKey: keyframeEvery,
                AVVideoAllowFrameReorderingKey: false,
                AVVideoExpectedSourceFrameRateKey: sourceFps * speed,
            ] as [String: Any],
        ]
        let writerInput = AVAssetWriterInput(mediaType: .video, outputSettings: settings)
        writerInput.expectsMediaDataInRealTime = false
        writerInput.mediaTimeScale = 90000 // divisible by 24, 25, 30, 60, 120 and 240 fps
        let adaptor = AVAssetWriterInputPixelBufferAdaptor(
            assetWriterInput: writerInput,
            sourcePixelBufferAttributes: [
                kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
                kCVPixelBufferWidthKey as String: outWidth,
                kCVPixelBufferHeightKey as String: outHeight,
            ]
        )
        guard reader.canAdd(readerOutput), writer.canAdd(writerInput) else { throw VideoConverterError.failed("cannot set up the conversion") }
        reader.add(readerOutput)
        writer.add(writerInput)
        writer.shouldOptimizeForNetworkUse = true // moov first, like the Android output

        hold(reader, writer)

        guard reader.startReading() else { throw VideoConverterError.failed("\(reader.error?.localizedDescription ?? "cannot start reading")") }
        guard writer.startWriting() else {
            reader.cancelReading()
            throw VideoConverterError.failed("\(writer.error?.localizedDescription ?? "cannot start writing")")
        }
        writer.startSession(atSourceTime: .zero)

        let imageContext = CIContext()
        let colorSpace = CGColorSpace(name: CGColorSpace.sRGB)
        let turn = orientation(of: source.transform)
        let totalSeconds = source.duration.seconds
        let queue = DispatchQueue(label: "fletchr.video-converter")
        let pump = Pump(reader: reader, readerOutput: readerOutput, writer: writer, writerInput: writerInput, adaptor: adaptor)

        let result: ConvertResult
        do {
            result = try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<ConvertResult, Error>) in
                let complete: (Result<ConvertResult, Error>) -> Void = { outcome in
                    if self.claimEnd() { continuation.resume(with: outcome) }
                }
                self.arm(complete)

                var firstTime: CMTime?
                var lastSeconds = 0.0
                var frames = 0

                pump.writerInput.requestMediaDataWhenReady(on: queue) {
                    while pump.writerInput.isReadyForMoreMediaData {
                        let step: ConvertStep = autoreleasepool {
                            guard let sample = pump.readerOutput.copyNextSampleBuffer() else {
                                if pump.reader.status == .failed { return .failed(VideoConverterError.failed("\(pump.reader.error?.localizedDescription ?? "read error")")) }
                                return .finished
                            }
                            guard let picture = CMSampleBufferGetImageBuffer(sample) else { return .failed(VideoConverterError.failed("a frame without a picture")) }
                            let time = CMSampleBufferGetPresentationTimeStamp(sample)
                            let start = firstTime ?? time
                            firstTime = start
                            let relative = CMTimeSubtract(time, start).seconds
                            let at = CMTime(seconds: relative / speed, preferredTimescale: 90000)

                            guard let pool = pump.adaptor.pixelBufferPool else { return .failed(VideoConverterError.failed("no buffer pool")) }
                            var target: CVPixelBuffer?
                            guard CVPixelBufferPoolCreatePixelBuffer(nil, pool, &target) == kCVReturnSuccess, let target else {
                                return .failed(VideoConverterError.failed("no buffer"))
                            }
                            var image = CIImage(cvPixelBuffer: picture).oriented(turn)
                            image = image.transformed(by: CGAffineTransform(translationX: -image.extent.origin.x, y: -image.extent.origin.y))
                            image = image.transformed(by: CGAffineTransform(scaleX: CGFloat(outWidth) / image.extent.width, y: CGFloat(outHeight) / image.extent.height))
                            imageContext.render(image, to: target, bounds: CGRect(x: 0, y: 0, width: outWidth, height: outHeight), colorSpace: colorSpace)

                            guard pump.adaptor.append(target, withPresentationTime: at) else {
                                return .failed(VideoConverterError.failed("\(pump.writer.error?.localizedDescription ?? "cannot write a frame")"))
                            }
                            frames += 1
                            lastSeconds = at.seconds
                            if totalSeconds > 0 { progress(min(100, max(0, relative / totalSeconds * 100))) }
                            return .more
                        }
                        switch step {
                        case .more:
                            continue
                        case .failed(let error):
                            pump.reader.cancelReading()
                            pump.writer.cancelWriting()
                            complete(.failure(error))
                            return
                        case .finished:
                            pump.writerInput.markAsFinished()
                            pump.writer.finishWriting {
                                if pump.writer.status == .completed {
                                    let bytes = ((try? FileManager.default.attributesOfItem(atPath: output.path))?[.size] as? Int) ?? 0
                                    complete(.success(ConvertResult(bytes: bytes, durationMs: lastSeconds * 1000, frames: frames, convertMs: Int(Date().timeIntervalSince(started) * 1000))))
                                } else {
                                    complete(.failure(VideoConverterError.failed("\(pump.writer.error?.localizedDescription ?? "cannot finish the file")")))
                                }
                            }
                            return
                        }
                    }
                }
            }
        } catch {
            try? FileManager.default.removeItem(at: output) // nothing half-written stays behind
            hold(nil, nil)
            throw error
        }
        hold(nil, nil)
        return result
    }

    /// Stops the conversion that is running; its `convert` ends with `.cancelled`.
    func cancel() {
        lock.lock()
        let reader = self.reader
        let writer = self.writer
        let finish = self.finish
        lock.unlock()
        reader?.cancelReading()
        writer?.cancelWriting()
        finish?(.failure(VideoConverterError.cancelled))
    }
}
