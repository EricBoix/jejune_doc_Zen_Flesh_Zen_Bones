import re
from pdf_to_markdown import (
    ChapterSplitter,
    GeometryDeclaration,
    MultiplePatternSplitter,
    NameLessSinglePatternSplitter,
    StructuralInfoBase,
)
from Sanitizer import Sanitizer


class StructuralInfo(StructuralInfoBase):
    # The structural information per se with extension specifics
    # - "type" can be "illustration" (with an optional "header" boolean flag)
    # - a "chapter_info" can have an optional "illumination_delimiter"

    # The typographic rules of this book (see pdf-to-markdown, docs/). Declared
    # by the behaviour of the converter before the rules existed: the evidence
    # for this book is still to be gathered.
    valid_rules = frozenset(
        {
            "LowercaseTailContinues",
            "UnpunctuatedHeadContinues",
            "CompleteHeadUppercaseTailStartsParagraph",
            "ReadingOrderIsLineOrder",
            "SpacedEllipsisIsAnEllipsis",
            "LayoutTextCarriesIndentationAndColumns",
            "BlockquoteRepeatingParagraphIsDropped",
            "NumberedItemStartingAPageIsNotAContinuation",
            "IndentedTailStartsParagraph",
            "TableRowCutHasEmptyCellAndLowercaseStart",
            "DiacriticsFoldToBaseLetters",
            "SmileyGlyphsFoldToAnEmoticon",
            "FootnoteMarkIsDropped",
        }
    )

    # The geometry of the pages (see pdf-to-markdown, GeometryDeclaration and
    # docs/design_exact_geometry.md), the sizes being the effective size in tenths
    # of a point. The book has one raised mark, the asterisk of a note on page 127
    # ("Joshu answered: "Mu." *"), set at 8.7 points (87), 4 points above the
    # baseline of its line (an offset of at most 5). The text is set at 15 points.
    # A first line of a page that starts to the right of the line below it sticks
    # out by 22 points (8 pages measured, none between 0 and 22): 10 lies in that
    # gap (rule IndentedTailStartsParagraph).
    geometry = GeometryDeclaration(
        first_line_indent_in_points=10,
        raised_mark_sizes_in_tenths=frozenset({87}),
        raised_mark_maximum_offset=5,
    )

    class chapter_splitter(ChapterSplitter):
        """Chapter splitter for Zen Flesh, Zen Bones.

        Detects chapter boundaries based on:
        1. Static declarations in pages_info (type == "chapter")
        2. Pattern matching the chapter title followed by the distributor name
        """

        def __init__(self, structural_info):
            self.distributor_name_pattern = r"OceanofPDF[.]com"
            # Three whitespaces (more or less)
            chapter_name_extractor_regex = r"(\n){3}"
            # The pattern that should match a chapter title definition
            chapter_name_separator_regex = (
                # a bunch of capital letters, or digits with possible white
                # spaces and/or returns
                r"[A-Z\d (\n)]+"
                # _exactly_ three returns,
                + r"(?<!(\n))"
                + chapter_name_extractor_regex
                + r"(?!(\n))"
                # at least 8 white spaces,
                + r"( *){8}"
                # a specific string (refer above)
                + self.distributor_name_pattern
            )
            # The maximum number of characters within an extracted page to look
            # for a chapter title:
            chapter_name_separator_first_occurrence = 100
            ChapterSplitter.__init__(
                self,
                structural_info,
                chapter_name_separator_regex,
                chapter_name_extractor_regex,
                chapter_name_separator_first_occurrence,
            )

        def extract_chapter_name(self, extracted_page, chapter_name):
            """Remove chapter name from page text."""
            # If distributor pattern not in text, use simple removal
            if re.search(self.distributor_name_pattern, extracted_page.text) is None:
                ChapterSplitter.extract_chapter_name(self, extracted_page, chapter_name)
                return
            # For regex-detected chapters (with distributor pattern), remove
            # the full pattern
            extracted_page.text = re.sub(self.separator_regex, "", extracted_page.text)

    class sub_chapter_splitter(MultiplePatternSplitter):
        def __init__(self):
            # Sub-chapters typically start with e.g.
            #    "85. Time to Die\n\n".
            # We thus need to define three parts for the pattern
            # 1. the chapter number (refer to the peculiarities section of the
            #    Readme.md for an explanation on which there can be one or no
            #    occurrence of the whitespace character)
            chapter_number_pattern = r"\d+\.[ ]?"
            # 2. the name of the chapter per se
            # (The text of the pages is plain ASCII, see TextExtractor)
            chapter_name_pattern = r"[A-Za-z-'|?|!|,| ]+"
            # 3. the two trailing return
            chapter_name_trailing_returns = r"\n\n"

            breaking_pattern_one = (
                chapter_number_pattern
                + chapter_name_pattern
                + chapter_name_trailing_returns
            )
            # The above pattern works and the chapter name that matches can be
            # safely extracted when this chapter appears at the head of a page.
            # But when the chapter happens in the middle of the page then
            # they are three \n in sequence to separate the chapters. A
            # typical mid-page chapter page is thus e.g.
            #              "\n\n\n86. The Living Buddha and the Tubmaker\n\n"
            # The pattern thus becomes r"(\n\n\n)\d+\.[ ][A-Za-z| ]+"
            middle_page_chapter_name_heading_returns = r"\n\n\n"
            breaking_pattern_two = (
                middle_page_chapter_name_heading_returns + breaking_pattern_one
            )
            # Technical variables:
            breaking_patterns = [
                breaking_pattern_one,
                breaking_pattern_two,
            ]
            MultiplePatternSplitter.__init__(
                self,
                breaking_patterns,
                chapter_number_pattern + chapter_name_pattern,
            )

    class lowest_level_to_paragraph_splitter(NameLessSinglePatternSplitter):
        def __init__(self):
            # The paragraph termination varies within the document:
            #  - within the Foreword chapter it takes the form of a double
            #    newline character
            #  - but within the "101 Zen Stories" the paragraph termination
            #    takes the form of a newline character followed by three
            #    whitespaces.
            # Deal with both cases. Additionally, notice that we must avoid
            # having two capturing groups: refer to e.g.
            # https://stackoverflow.com/questions/11320231/re-split-with-multiple-arguments-or-returns-none
            # and thus patterns are NOT wrapped in parentheses.
            breaking_pattern = r"\n\n" + r"|" + r"\n    "
            NameLessSinglePatternSplitter.__init__(self, breaking_pattern)

    # Document / Chapter / SubChapter / Paragraphs
    level_names = ("Chapter", "SubChapter")
    level_splitters = (chapter_splitter, sub_chapter_splitter)

    @property
    def total_page_number(self) -> int:
        return 209

    def __init__(self):
        StructuralInfoBase.__init__(self)
        self._sanitizer = Sanitizer(self)
        # FIXME: could the book_title be extracted automatically ?
        self.book_title = "ZEN FLESH, ZEN BONES"

        self._pages_info = {
            0: {"drop_page": True},  # Front cover
            1: {"drop_page": True},  # Book title
            2: {"drop_page": True},  # Table Of Content (TOC)
            3: {"drop_page": True},  # ...
            4: {"drop_page": True},  # ...
            5: {"drop_page": True},  # ...
            6: {"drop_page": True},  # end of TOC
            7: {
                # Alas the first chapters does not follow the pattern allowing
                # it to be extracted automatically. This is thus a manual
                # override of the default chapter extraction mechanism:
                "type": "chapter",
                "chapter_info": {
                    "name": "Foreword",
                },
                "typo_and_fix": {
                    "typo": "Centreing",
                    "fix": "Centering",
                },
            },
            10: {"paragraph_fits_on_page": True},
            14: {
                "typo_and_fix": {
                    # Yes there is a lot of extra whitespaces in the original
                    "typo": "Sometimes  when  becomes  thoroughly",
                    "fix": "Sometimes when he becomes thoroughly",
                },
            },
            15: {
                "typo_and_fix": {
                    "typo": "utterly ashamed",
                    "fix": "utterly ashamed.",
                },
            },
            22: {
                "typo_and_fix": {
                    "typo": "stea1.",
                    "fix": "steal.",
                },
            },
            23: {
                "typo_and_fix": [
                    {
                        # Missing leading quote (extra whitespaces in the original)
                        "typo": "I  am  not  going  to-be  alive",
                        "fix": "'I am not going to-be alive",
                    },
                    {
                        # Missing trailing quote
                        "typo": "seven  days\nfrom now.",
                        "fix": "seven days from now.'",
                    },
                ],
            },
            25: {
                "typo_and_fix": [
                    {
                        "typo": "to  be\ntreated so unjustly.",
                        "fix": "to be treated so unjustly.'",
                    },
                    {
                        "typo": "I  might  decide  to  do",
                        "fix": "'I might decide to do",
                    },
                ],
            },
            29: {
                "typo_and_fix": {
                    "typo": "especially  not",
                    "fix": "'especially not",
                },
            },
            30: {
                "typo_and_fix": {
                    "typo": "The funeral ceremony",
                    "fix": "'The funeral ceremony",
                },
            },
            32: {
                "typo_and_fix": {
                    "typo": "St Mattew",
                    "fix": "St Matthew",
                },
            },
            33: {
                "typo_and_fix": {
                    "typo": '"I will try it.',
                    "fix": "'I will try it.",
                },
            },
            34: {
                "typo_and_fix": [
                    {
                        "typo": "be was free",
                        "fix": "he was free",
                    },
                    {
                        "typo": '"You are',
                        "fix": "'You are",
                    },
                ]
            },
            36: {
                "typo_and_fix": {
                    "typo": "That is not good",
                    "fix": "'That is not good",
                },
            },
            37: {
                "typo_and_fix": {
                    "typo": "hue realization",
                    "fix": "true realization",
                },
            },
            38: {
                "typo_and_fix": {
                    "typo": "That will never",
                    "fix": "'That will never",
                },
            },
            39: {
                "typo_and_fix": {
                    "typo": "explained  later.'",
                    "fix": "explained later, '",
                },
            },
            41: {
                "typo_and_fix": {
                    "typo": "Zennun",
                    "fix": "Zen nun",
                },
            },
            44: {
                "typo_and_fix": [
                    {
                        "typo": '"I understand',
                        "fix": "'I understand",
                    },
                    {
                        "typo": "bur he",
                        "fix": "but he",
                    },
                ]
            },
            45: {"drop_page": True},  # Empty page
            49: {
                "typo_and_fix": [
                    {
                        "typo": "Tell him to",
                        "fix": "'Tell him to",
                    },
                    {
                        "typo": "see that fellow.",
                        "fix": "see that fellow.'",
                    },
                ]
            },
            50: {
                "typo_and_fix": {
                    "typo": '"You  cannot',
                    "fix": "'You cannot",
                },
            },
            67: {"drop_page": True},  # Empty page
            76: {
                "typo_and_fix": [
                    {
                        "typo": "m  he",
                        "fix": "and he",
                    },
                    {
                        "typo": "wt Isten to this",
                        "fix": "not listen to this.",
                    },
                ]
            },
            87: {"drop_page": True},  # Empty page
            125: {"paragraph_fits_on_page": True},
            181: {"paragraph_fits_on_page": True},
            182: {"paragraph_fits_on_page": True},
            195: {"paragraph_fits_on_page": True},
            201: {"paragraph_fits_on_page": True},
            202: {
                "typo_and_fix": {
                    "typo": "yorself",
                    "fix": "yourself",
                },
            },
            203: {
                "paragraph_fits_on_page": True,
                "typo_and_fix": {
                    "typo": "sound a-u-m without any a or m",
                    "fix": "sound a-u-m without any a or m.",
                },
            },
            205: {
                "paragraph_fits_on_page": True,
                "typo_and_fix": {
                    "typo": "0 Beloved",
                    "fix": "O beloved",
                },
            },
            207: {
                "type": "chapter",
                "chapter_info": {
                    "name": "What Is Zen?",
                },
            },
        }

    @property
    def pages_info(self) -> dict:
        return self._pages_info

    def convert_to_logical_page_number(self, page_number):
        return page_number

    def sanitize_page_text(self, extracted_page):
        self._sanitizer.sanitize_page_text(extracted_page)
