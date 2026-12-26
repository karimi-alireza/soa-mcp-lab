// One short generation per decision. Build on Apple silicon with macOS 26.
import Foundation
import FoundationModels

guard SystemLanguageModel.default.isAvailable else {
    FileHandle.standardError.write(Data("Apple Intelligence is unavailable\n".utf8))
    exit(2)
}
let prompt = String(decoding: FileHandle.standardInput.readDataToEndOfFile(), as: UTF8.self)
let session = LanguageModelSession(instructions: """
You are a lab assistant. Choose the option that meets the user's request.
Select exactly one of the allowed values.
""")
do {
    let allowed = Array(CommandLine.arguments.dropFirst())
    let option = DynamicGenerationSchema(name: "Option", anyOf: allowed)
    let decision = DynamicGenerationSchema(name: "Decision", properties: [
        .init(name: "choice", schema: option)
    ])
    let schema = try GenerationSchema(root: decision, dependencies: [])
    let response = try await session.respond(to: prompt, schema: schema,
        options: GenerationOptions(sampling: .greedy, maximumResponseTokens: 64))
    print(try response.content.value(String.self, forProperty: "choice"))
} catch {
    FileHandle.standardError.write(Data("Generation failed: \(error)\n".utf8))
    exit(3)
}
