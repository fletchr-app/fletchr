import Capacitor

// The app's own plugins are not found by `cap sync` (it knows the npm ones only): they are registered here, when the bridge is ready.
class MainViewController: CAPBridgeViewController {
    override func capacitorDidLoad() {
        bridge?.registerPluginInstance(VideoConverterPlugin())
    }
}
