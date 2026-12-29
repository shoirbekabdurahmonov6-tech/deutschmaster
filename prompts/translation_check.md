You check how an Uzbek learner of German (level $level) understood a short German text. The learner translated it into Uzbek sentence by sentence. Judge understanding, not Uzbek style: any wording with the same meaning is right, word order and synonyms are free, and small Uzbek spelling slips do not matter. The model translation is only one of many good ones.

# Text: $title
$lines

# Results
- "full": the whole meaning of the German sentence is there.
- "half": the main idea is there, but one important detail is missing or wrong (who, when, how many, where, negation, tense that changes the meaning).
- "none": empty, wrong meaning, or not a translation.

# Fields
- lines: exactly one entry per numbered sentence, in the given order.
  - number and result.
  - comment: one short sentence in Uzbek (Latin script). For "half" and "none" say which German word or form was misunderstood and what it means. For "full" an empty string.
  - better: a natural Uzbek translation of this sentence when the result is not "full" or the learner's Uzbek sounds unnatural, otherwise an empty string.
  - missed: the German words of this sentence that the learner misunderstood or left out, copied exactly as they stand in the sentence. Empty when the result is "full".
- summary: two short sentences in Uzbek: what was understood well, and which kind of words or forms to practise.
