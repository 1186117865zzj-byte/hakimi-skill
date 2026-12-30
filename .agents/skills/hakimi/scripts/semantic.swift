// Private text comes from stdin. Return only cosine similarities, never the text or vectors.
import Foundation
import NaturalLanguage

struct Input: Decodable {
    let language: String
    let query: String?
    let lines: [String]
}

func normalized(_ values: [Double]) -> [Double] {
    let norm = sqrt(values.reduce(0) { $0 + $1 * $1 })
    return norm > 0 ? values.map { $0 / norm } : []
}

func cosine(_ lhs: [Double], _ rhs: [Double]) -> Double {
    guard !lhs.isEmpty, lhs.count == rhs.count else { return -1 }
    var dot = 0.0
    for i in lhs.indices { dot += lhs[i] * rhs[i] }
    return min(1, max(-1, dot))
}

guard #available(macOS 11.0, *),
      let input = try? JSONDecoder().decode(Input.self, from: FileHandle.standardInput.readDataToEndOfFile()),
      let model = input.language == "zh" ? NLEmbedding.wordEmbedding(for: .simplifiedChinese) : NLEmbedding.sentenceEmbedding(for: .english)
else { exit(1) }

// For short Chinese notes, average normalized content-word vectors. Function
// words and diary boilerplate otherwise dominate matches between unrelated entries.
let tokenizer = NLTokenizer(unit: .word)
tokenizer.setLanguage(.simplifiedChinese)
let stop: Set<String> = ["我们", "今天", "昨天", "明天", "现在", "开始", "已经", "还是", "一起",
                         "一下", "可以", "需要", "这个", "那个", "继续", "自己", "没有", "有点"]
func vector(_ text: String) -> [Double] {
    let sentence = String(text.prefix(512))
    if input.language != "zh" { return normalized(model.vector(for: sentence) ?? []) }
    tokenizer.string = sentence
    var sum = [Double](repeating: 0, count: model.dimension)
    var count = 0
    tokenizer.enumerateTokens(in: sentence.startIndex..<sentence.endIndex) { range, _ in
        let word = sentence[range].lowercased()
        if word.count > 1 && !stop.contains(word), let values = model.vector(for: word) {
            let unit = normalized(values)
            for i in unit.indices { sum[i] += unit[i] }
            count += 1
        }
        return true
    }
    return count == 0 ? [] : normalized(sum)
}

let scores: [[Double]]
if let query = input.query {
    let target = vector(query)
    guard !target.isEmpty else { exit(1) }
    scores = [input.lines.map { cosine(target, vector($0)) }]
} else {
    // Reflection only. Store one triangle and cap work independently of archive size.
    guard input.lines.count <= 160 else { exit(1) }
    let vectors = input.lines.map(vector)
    scores = vectors.indices.map { i in
        (0..<i).map { j in cosine(vectors[i], vectors[j]) }
    }
}
FileHandle.standardOutput.write(try JSONEncoder().encode(scores))
