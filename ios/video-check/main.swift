import Foundation

// Used by ios/video-check/check.sh on a macOS runner: converts one file with the real converter and prints what it reports.
//   video-check INPUT OUTPUT HEIGHT BITRATE
let args = CommandLine.arguments
guard args.count == 5, let height = Int(args[3]), let bitrate = Int(args[4]) else {
    FileHandle.standardError.write(Data("usage: video-check INPUT OUTPUT HEIGHT BITRATE\n".utf8))
    exit(2)
}
let input = URL(fileURLWithPath: args[1])
let output = URL(fileURLWithPath: args[2])

do {
    let info = try await VideoConverter.inspect(input)
    print("inspect: \(info)")
    print("thumbnail: \(await VideoConverter.thumbnail(input)?.count ?? 0) bytes")
    let result = try await VideoConverter().convert(input: input, output: output, height: height, bitrate: bitrate, speed: 1, keyframeSeconds: 10.0 / info.fileFps) { _ in }
    print("convert: \(result)")
} catch let error as VideoConverterError {
    FileHandle.standardError.write(Data("\(error.code): \(error.message)\n".utf8))
    exit(1)
} catch {
    FileHandle.standardError.write(Data("\(error)\n".utf8))
    exit(1)
}
