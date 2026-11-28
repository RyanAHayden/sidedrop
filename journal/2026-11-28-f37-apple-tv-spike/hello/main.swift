// F37 spike: the smallest tvOS app, built with swiftc alone (no Xcode project) on the MacBook.
import SwiftUI

@main
struct HelloTV: App {
    var body: some Scene {
        WindowGroup { Text("SideDrop tvOS spike").font(.largeTitle) }
    }
}
