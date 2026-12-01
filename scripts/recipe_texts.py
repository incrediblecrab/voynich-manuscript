#!/usr/bin/env python3
"""Extract lineated medieval reading texts from the supplied edition OCRs."""

import argparse
import hashlib
import heapq
import re
from pathlib import Path


AUSTIN = "twofifteenthcent00austuoft.txt"
LIBER = "libercurecocorum00morr.txt"
PRICKE = "prickeofconscien00roll.txt"
AYENBITE = "danmichelsayenbi00lauruoft.txt"
SOURCE = {"harley279": AUSTIN, "harley4016": AUSTIN, "libercure": LIBER, "pricke": PRICKE,
          "ayenbite": AYENBITE}

# Austin p. 5, "'POTAGE  DYVERS.", not the Kalendare on pp. 1-4.
# P. 56, "Amen.", closes the three books. The Conuiuia on pp. 57-64
# are bills of fare, not recipes; "[!En*  of  Sari.  &(&.  279.]" ends the MS.
H279_START = "'POTAGE  DYVERS."
H279_END = "Amen."
# Austin p. 69, "Here  Begiimeth0  A  Boke  of  Kokery.", AFTER both
# the editorial contents and the banquets. P. 107 ends "chard  warden.";
# the next section heading is literally "ASHMOLE  MS.  1439.    SAUCES."
# (1439 here, although the title page says 1429).
H4016_START = "Here  Begiimeth0  A  Boke  of  Kokery."
H4016_END = "ASHMOLE  MS.  1439.    SAUCES."

# Morris p. 1: "AUTHOE'S  PEEFACE." introduces Michel, not Morris.
# "Holy  archan[g]le  Michael" starts verse; both the verse and the
# manuscript's own table of contents intervene before the main prose.
AY_PREFACE = "AUTHOE'S  PEEFACE."
AY_PRAYER = "Holy  archan[g]le  Michael"
# P. 5: "THE    TEX    BEHESTS." follows the last contents entry (.84. b.).
# P. 271 ends the appended devotional texts. "NOTES." on the next page
# starts Morris's notes (and recurs as a running head in those notes).
AY_MAIN = "THE    TEX    BEHESTS."
AY_END = "NOTES."

# Physical rows guard the column maps against a different OCR or line wrap.
# (Opening row, opening marker, include it?, closing row, excluded marker.)
SPANS = {
    "harley279": [(1306, H279_START, False, 3705, H279_END)],
    "harley4016": [(5110, H4016_START, False, 6953, H4016_END)],
    "libercure": [
        (103, "Now  speke  I  wele  a  lytul  more", True, 132,
         "Incipit  tabula  cure,  primo,  de  potagiis : —"),
        (408, "Now  slyjtcs  of  cure  wylle  I  pveche ,", True, 3232,
         "Explicit  Liber  cure  Cocorum."),
    ],
    "pricke": [(3499, "pe  myght  of  pe  Fader  almyghty,", True, 22791,
                "Explicit  tractus  qui  dicitur,  Stimulus  Consciencie.")],
    "ayenbite": [(9454, AY_PREFACE, False, 9465, AY_PRAYER),
                 (9728, AY_MAIN, False, 32705, AY_END)],
}


def compact(s):
    return " ".join(s.split())


def locate(lines, marker, after=0):
    hits = [i for i in range(after, len(lines)) if lines[i].strip() == marker]
    if len(hits) != 1:
        raise ValueError(f"expected one whole-line marker {marker!r}, found {len(hits)}")
    return hits[0]


# The scan of Austin pp. 73-74 overlaps adjacent pages. Keep the
# recognizable part of the target column. Do not supply the missing words
# from another recipe or from the parallel manuscript.
KEEP_BEFORE = {
    5308: " serue it forth.", 5309: " jt", 5312: " tiLoes,",
    5313: " ike Creme", 5314: " of egges,", 5315: " ?soden",
    5316: " jiary", 5318: " sette fe Coffyns", 5319: ", and putte the licowr",
    5322: " aire buttes", 5324: " And putte thereto", 5326: " togidre til",
}
KEEP_FROM = {
    5112: "HPake", 5114: "Betus", 5361: "ates, prunes", 5363: "-^eous,",
    5365: "lituft ;", 5372: "strelne hem", 5373: "take faire Mary",
    5374: "P.aire co%", 5375: "thei be hard", 5376: "And put hem into",
    5377: "^ast sugur", 5378: "be in lenton", 5382: "new it small",
}


def cut_at(text, marker, keep_right):
    pos = text.find(marker)
    if pos == -1:
        raise ValueError(f"expected column divider {marker!r} in {text!r}")
    return (text[pos:] if keep_right else text[:pos]).strip()


PAGE_HEAD = re.compile(r"\bCOOKERY\s+BOOK\b")
FIRST_NOTE = re.compile(r"^(?:1\s|i\s+(?:If\.|lid\.|leaf\b|Added from D\.)|>\s+leaf\b)")
PILCROW = re.compile(r"(?:^| )\d*(?:\^[fjJ|\[\]]?|If|U|H|f|[*«][fj\[]+)"
                     r"(?: [*\d]+)? +(?=Take\b|Lete\b|Kutte\b)")


def austin_pages(rows, name):
    page = []
    for row in rows:
        if PAGE_HEAD.search(row[1]):
            yield page, True
            page = []
        else:
            page.append(row)
    # Page 56 has no footnotes; p. 107 has "1  specially." and then "108".
    yield page, name == "harley4016"


def austin(rows, name):
    for page, has_notes in austin_pages(rows, name):
        if has_notes:
            # Find note 1 from the bottom. A body line can ALSO begin with
            # a numeral (e.g. "1  it  on  f  e  fyre", "1  Quayle  rested").
            first = next((i for i in reversed(range(len(page)))
                          if FIRST_NOTE.match(compact(page[i][1]))), None)
            if first is None:
                raise ValueError(f"{name}: no footnote block before next page")
            page = page[:first]
        for n, raw in page:
            s = compact(raw)
            if not s or s in {"4 LECHE VYATINDEZ.", "XHERE BEGYNNYTH DYUERSE BAKE METIS.",
                              "V", "?/•"}:
                continue
            if name == "harley4016":
                if n in (5366, 5368, 5380):
                    continue
                if n in KEEP_BEFORE:
                    s = cut_at(s, KEEP_BEFORE[n], False)
                if n in KEEP_FROM:
                    s = cut_at(s, KEEP_FROM[n], True)
                m = PILCROW.search(s)
                if m:
                    s = s[m.end():]
            if "—" in s:
                # One heading has two dashes. Not every body begins "Take".
                s = s.rsplit("—", 1)[1].lstrip(" -")
            elif s.startswith(".Cxlyj. "):
                # No separate title: "Ryjth so Caboges1 Ben seruyd, ..."
                s = s.partition(" ")[2]
            yield n, s


# Physical lines of the Morris OCR. Short titles and short verses have
# exactly the same typography in plain text. List the rubrics rather than
# dropping, for instance, every short line or every line starting "For".
# Lines 471, 491 and 500 introduce dishes but also supply half a couplet.
LIBER_RUBRICS = {
    540, 580, 610, 629, 652, 682, 709, 732, 754, 776, 794, 810, 824, 840,
    867, 891, 918, 941, 955, 980, 1004, 1016, 1031, 1043, 1054, 1079,
    1089, 1104, 1140, 1152, 1166, 1187, 1199, 1255, 1265, 1280, 1300,
    1312, 1335, 1355, 1367, 1383, 1403, 1417, 1430, 1447, 1470, 1489,
    1518, 1537, 1560, 1584, 1592, 1602, 1612, 1640, 1659, 1682, 1706,
    1714, 1723, 1747, 1762, 1770, 1782, 1794, 1804, 1820, 1830, 1852,
    1862, 1876, 1894, 1902, 1921, 1940, 1962, 1980, 2009, 2058, 2083,
    2092, 2114, 2126, 2141, 2183, 2196, 2217, 2232, 2248, 2266, 2286,
    2311, 2321, 2332, 2346, 2363, 2394, 2426, 2442, 2454, 2476, 2526,
    2557, 2601, 2640, 2655, 2701, 2723, 2746, 2763, 2797, 2807, 2821,
    2846, 2869, 2882, 2892, 2923, 2940, 2965, 2977, 2991, 3018, 3042,
    3054, 3067, 3089, 3117, 3136, 3149, 3184, 3196, 3221,
}
LIBER_NOTES = {
    466, 603, 605, 737, 788, 835, 906, 907, 961, 1022, 1131, 1176, 1239,
    1242, 1291, 1344, 1345, 1346, 1397, 1442, 1511, 1513, 1579, 1635,
    1689, 1742, 1834, 1935, 2047, 2103, 2153, 2207, 2208, 2255, 2300,
    2343, 2352, 2421, 2534, 2596, 2663, 2829, 2872, 2931, 3029, 3076,
    3140, 3200,
}
LIBER_HEAD = re.compile(r"^(?:\d+ )?\S+ \S+ [CO]OCO\S*", re.I)


def liber(rows):
    for n, raw in rows:
        s = compact(raw)
        if s and n not in LIBER_RUBRICS and n not in LIBER_NOTES and not LIBER_HEAD.match(s):
            yield n, s


# Morris prints a modern English synopsis OUTSIDE the verse column. The
# OCR interleaves its rows with the poem; often there is no gutter left at
# all. This is a layout map, not a modernization or a second transcription.
# a-b omits inclusive physical rows; n:k trims k whitespace fields from the
# left of row n (negative: from the right); a bare n omits just that row.
PRICKE_LAYOUT = """
3536-3544 3600 3669-3672 3737-3740 3795-3801 3853-3856 3910-3916
3974-3980 4035-4041 4074:1 4077:1 4082:1 4084:1 4088:1 4091:1 4095:1
4099-4105 4119-4121 4124:-3 4126 4128:-3 4170-4179
4227:3 4229 4231:2 4236-4241 4280-4317
4325:4 4327 4329:3 4331 4334:3 4336 4338:1 4355:3 4357 4359:3 4373-4380
4382:-2 4384 4386:-3 4423:-2 4442-4458 4469:4 4471 4479:2 4480:4
4492:1 4519-4522 4525:-1 4527:-2 4550:-3 4552 4554:-2 4590:-1 4592-4605
4632:3 4649:4 4650:1 4663:3 4665 4667:4 4669 4671:3 4673-4685
4730:-5 4732:-1 4734:-3 4736 4738:-3 4739:-2 4741:-3 4756-4765
4770:4 4771:1 4780:2 4782 4784:2 4786 4796:3 4816-4819
4832:-4 4834 4836:-3 4838 4855:-3 4857 4886-4895
4905:4 4907 4909:4 4911 4913:2 4924:2 4926 4928:2 4939:3 4940:1 4950-4957
4994:-3 4996 4998:-3 5000 5001:-1 5018:-3 5020 5022:-3 5023 5025:-1 5032-5035
5038:3 5040 5042:1 5065:5 5066:3 5070:4 5072 5074:1 5093:3 5095 5097:2
5100-5110 5164-5181 5184:5 5186 5188:2 5195:3 5197 5199:3 5225-5226
5227:2 5242-5248 5265:-4 5267 5269:-3 5291:-1 5309:-2 5311 5313:-3 5315
5317:-3 5319 5324-5338 5353:2 5358:3 5368-5376 5379:2 5390:1 5391:2
5401-5407 5413:-4 5415 5417:-3 5418:-1 5420:-2 5422:-2 5436:-3 5438
5440:-3 5442 5444:-2 5446 5448:-3 5450 5452:-3 5454 5456:-1 5468:-3 5470
5472:-4 5474 5476:-3 5482:-4 5484:-3 5496-5499 5507:3 5509:1 5517:2 5519:1
5527:3 5529-5535 5544:4 5546 5548:2 5550 5552:4 5554 5559:4 5561 5563:4
5565 5569 5577 5611:-3 5613:-3 5648-5654 5662:3 5664 5666:4 5667:5 5671:2
5683:4 5685 5687:1 5689 5691:1 5702:1 5703:2 5705-5714 5755:-3 5757:-1
5777-5787 5807:3 5809 5830:4 5832:2 5845-5854 5858:-3 5860 5878:-4 5880
5901:-3 5903 5905:-2 5910:-3 5912 5914:-3 5916 5918:-2 5933-5939
5944:2 5946 5948:3 5951 5972:3 5974 5976:3 5983:2 5985 5999-6004
6027:-2 6029 6043:-2 6045 6047:-1 6061:-2 6063 6065:-1 6070-6076
6102:3 6104 6106:3 6115:4 6117 6119:2 6135-6141 6151:-4 6174:-4 6176
6202:-4 6204:-4 6206:-1 6208 6215-6218 6225:3 6227 6229:3 6231 6232:3
6246:4 6248 6250:1 6277:3 6279:3 6282-6290 6334:-3 6335:-2 6342:-3 6344:-4
6349:-2 6351 6353:-4 6355-6368 6373:4 6375 6377:1 6387:3 6389 6391:2 6393
6414:3 6416 6418:4 6425-6438 6465:-2 6500:-1 6509 6563-6569 6622 6629-6638
6680:3 6682 6684:1 6686-6688 6698-6702 6736:-3 6738 6749:-3 6756:-2
6765 6767:-2 6775-6781 6817:4 6819 6821:4 6823 6825:1 6847:2
6850:2 6855-6861 6892:-3 6899:-3 6901 6915:-3 6917:-1 6933-6939
6945:3 6959:3 6961:4 6969:4 6970:1 6995-7008 7063-7110
7113:3 7116:2 7119:3 7123:3 7143:4 7145 7147:3 7149 7151:1 7167-7176
7189:-4 7191 7193:-2 7238:-3 7240:-2 7245-7251 7268:4 7270 7292:4 7294
7296:1 7313-7319 7322:-3 7350:-5 7352 7380:-2 7382 7391-7394
7399:3 7401 7403:3 7424:2 7426:2 7432:3 7434:4 7456-7459 7464:-3 7466
7487:-4 7489:-3 7508:-3 7510:-3 7530-7536 7547:3 7571:4 7591-7594
7613:-1 7614:-1 7616:-3 7618 7620:-3 7635:2 7653:-2 7655 7657:-2 7665-7668
7671:2 7673:4 7675 7699:4 7701 7727:4 7728:2 7735-7741 7752:-2 7754
7756:-2 7778:-3 7780:-1 7782:-4 7785:-2 7787:-1 7811-7817 7832:4 7834
7836:4 7840:4 7842 7872-7882 7914:-1 7915:-2 7917 7934-7943 7948:3 7949:2
7978:3 7980:2 7981 8000:4 8002 8004:1 8007-8013 8024:-4 8026 8028:-3
8030 8032:-1 8048:-4 8050:-1 8066:-3 8068 8070:-3 8072 8074:-3 8076:-1
8091-8097 8100:3 8102 8104:3 8106 8124:3 8136:4 8138:2 8157-8160
8164:-3 8166 8168:-3 8170 8200:-3 8202 8204:-3 8206 8218:-3 8220 8222:-3
8238-8241 8246:4 8248 8250:2 8252 8256:3 8258 8260:3 8262 8264:3
8268:3 8270 8277:5 8279 8281:5 8283 8290:3 8292 8294:2 8304:3 8306
8308:3 8310 8312:2 8316-8319 8324:-3 8326 8328:-4 8330 8349:-3 8351
8353:-4 8355 8381:-3 8383 8385:-1 8390-8396 8401:3 8403 8405:3 8406:4
8409:1 8418:3 8431:4 8433 8435:2 8441:4 8442:2 8448-8454
8487:-3 8489 8491:-3 8517:-3 8519:-3 8529-8541 8549:3 8551 8553:5
8562:4 8564 8566:4 8568 8578:3 8580:2 8581:3 8583 8604-8610 8621:-3
8623 8639:-3 8641:-2 8643:-1 8677-8690 8691:3 8708:2 8721:3 8723 8725:2
8727 8742:3 8744 8746:3 8748 8750:3 8756-8759 8769:-4 8771 8773:-3 8775
8777:-2 8794:-4 8796 8817:-4 8819:-1 8821 8823:-1 8834-8840
8843:3 8845 8847:3 8849 8851:2 8858:3 8860:4 8862:4 8864:4 8866:4
8867:1 8877:2 8880:4 8881:3 8883 8885:1 8906-8912 8917:-3 8919 8921:-1
8923:-2 8925:-1 8926:-2 8935:-2 8940:-2 8942 8944:-2 8967:-1 8986-8992
8995:3 8997 8999:2 9013:3 9015 9017:1 9025:2 9027 9029:4 9039:4 9041
9046:4 9048 9050:1 9052:2 9056:3 9061-9064 9105-9154 9163:3 9164:2
9175:2 9176:1 9185:4 9186:1 9192:4 9193:1 9195:1 9202-9205 9243:-3 9245
9247:-3 9263:-3 9265:-1 9275-9288 9295:1 9298:1 9301:3 9302:2 9305:1
9308:1 9315:2 9316:2 9331:3 9333 9335:4 9339-9360 9427-9447 9450:2 9452
9459:3 9460:1 9462:3 9477:3 9478:1 9480:2 9488:4 9490 9492:4 9493:2
9495 9497:2 9506-9515 9539:-4 9541 9543:-1 9559:-4 9561 9563:-3 9564:-1
9578:-2 9580 9582:-3 9584 9593-9599 9613:4 9615 9617:1 9623:4 9625 9627:3
9657 9659:3 9662-9675 9707:-3 9709 9711:-2 9718:-2 9720:-3 9741:-3 9743:-2
9746-9752 9763:4 9765 9767:3 9783:4 9784:1 9808:3 9809:1 9818-9831
9850:-1 9852 9854:-2 9904-9917 9930:3 9932:3 9933 9945:3 9946:3 9948 9950:2
9952 9960:3 9961:2 9978-9981 9985:-2 9987 9989:-2 9991:-2 10009:-2
10013 10033:-2 10035 10037:-4 10039 10041:-4 10043 10060-10066
10069:3 10071 10073:3 10075 10085:2 10087 10089:3 10091 10092:3 10094
10096:2 10125:3 10127 10129:3 10141-10144 10209-10245 10256:3 10258:1
10262:2 10264 10266:1 10275:3 10277 10280:2 10283:2 10286:3 10288
10292:3 10294 10297:2 10299 10302:3 10306:1 10311-10314 10382-10412
10426:3 10427:3 10453:1 10455:3 10478-10487 10541-10559 10579:4 10581
10583:3 10585 10597:3 10614:3 10619:2 10622-10658 10700-10723
10737:4 10739 10741:1 10776:3 10778 10780:3 10782:3 10786-10800
10844-10874 10894:3 10896 10898:3 10900 10902:2 10909:3 10911 10913:2
10948 10953:-3 10955:-1 10989:-3 11014:-2 11015:-1 11016-11025 11042:3
11044 11046:3 11053:4 11055 11057:3 11076:3 11078 11080:1 11083-11089
11094:-3 11096 11124:-3 11126:-4 11128 11155:-3 11157 11159:-2 11161-11168
11219-11224 11231-11261 11304-11333 11344:2 11346 11348:1 11368-11370
11372:3 11377:2 11380:1 11383:2 11386:1 11389:2 11392:1 11395-11401
11404:-1 11407:-1 11410:-1 11413:-1 11418:-3 11450:-4 11451:-1 11467-11473
11483:3 11484:3 11486 11488:4 11512:2 11514 11516:3 11527-11536
11544:-3 11546 11548:-3 11550 11553:-3 11583:-3 11585:-1 11587:-2
11598:-4 11600:-3 11610-11613 11627:3 11629 11631:4 11643:2 11645 11647:4
11649 11655:3 11657 11659:3 11672 11681:-2 11683 11685:-2 11715:-4
11717 11719:-4 11721:-1 11733:-3 11735 11737:-5 11741-11754
11769:4 11771 11773:2 11788:3 11790 11792:3 11797:4 11799:2 11802:3
11804 11806:4 11808 11821-11845 11855:-3 11915-11927 11948:1 11950:1
11953:1 11955:1 11957:1 11959:2 11965:3 11967:1 11979:4 11981 11983:1
11990-11996 12002:-2 12004 12006:-2 12008 12010:-1 12020:-3 12021 12023:-4
12025 12027:-2 12040:-1 12041:-1 12054:-3 12055:-1 12058
12065:3 12067 12070:3 12072 12076:3 12078 12080:1 12086:2 12087:2
12104:4 12106 12108:2 12110 12112:1 12124-12130 12175:-2 12177 12179:-3
12181 12200:-2 12202:-3 12205-12211 12225:3 12227 12229:4 12231 12233:3
12259:4 12261 12263:2 12268:5 12270 12272:2 12274:3 12280-12286
12339-12370 12377:1 12378:1 12380:1 12386 12388:3 12390 12392:2 12394
12396:2 12398:1 12399:3 12404:3 12406 12408:1 12410:3 12411:1 12420:3
12421:1 12433-12439 12467:-3 12469 12471:-2 12482:-1 12484:-1 12501:-2
12503 12505:-3 12510-12521 12534:3 12536 12538:3 12540 12542:1 12556:3
12557:1 12558:1 12559:2 12590 12597:-2 12599 12621:-4 12623:-1 12646:-3
12648 12650:-3 12652 12661:-4 12664-12673 12681:3 12683 12685:3 12687:1
12707:4 12709 12722:5 12724 12726:3 12734-12752 12795-12832
12841:4 12843 12845:1 12853:3 12855 12857:2 12873:4 12875 12877:2
12892-12903 12939:-4 12941 12943:-2 12971:-4 12973:-2 12976-12990
12996:4 13001:4 13003 13005:3 13008 13011:2 13013:3 13014:2 13020:2
13025:3 13027 13029:3 13031 13035:3 13037 13039:3 13041 13043:4 13046:3
13048:1 13050:4 13052 13059-13068 13071:-3 13073:-1 13078:-3 13092:-4
13094 13096:-3 13126:-3 13138-13141 13146:4 13162:3 13164 13166:3 13168
13178:4 13179:2 13180:2 13187:3 13189 13191:2 13197-13206
13214:-2 13216 13218:-1 13237:-3 13239:-1 13255:-3 13256:-2 13275-13278
13283:3 13285 13287:2 13291:3 13293 13295:3 13297 13299:3 13307:3 13309
13311:1 13323:3 13325 13327:4 13329 13331:3 13333 13355-13358
13361:-3 13363 13365:-3 13367 13369:-3 13371 13382:-3 13384 13403:-3 13405
13425:-4 13426:-1 13440 13443:3 13445 13447:3 13449 13451:3 13453 13455:4
13457 13467:3 13469 13471:2 13476:2 13477:4 13479 13493:3 13495 13497:4
13499 13514-13527 13533:-3 13535 13597-13608 13613:3 13615 13637:3
13656:3 13658 13660:1 13665-13668 13670:-3 13672 13674:-3 13676
13705:-4 13706 13722:-4 13740-13749 13754:3 13756 13758:1 13782:3 13784:2
13797:3 13799 13801:1 13811-13822 13837:-2 13839:-4 13841 13843:-3
13845 13847:-3 13849 13851:-3 13860:-3 13862 13864:-2 13874:-3
13876 13878:-1 13884:-4 13886 13888:-3 13891:-3 13893 13895:-2 13897 13899:-2
13904 13911:2 13913 13915:4 13917 13919:1 13926:3 13928 13930:4 13931:2
13943:3 13945 13947:2 13961-13964 13967:-3 13969 13971:-3 13973 13993:-1
13994:-2 14014:-4 14016 14018:-3 14020 14040-14045 14058:3 14059:2
14087:3 14089 14091:2 14097-14107 14158-14178 14182:2 14184 14186:3
14188 14214:4 14215:2 14216:1 14238-14244 14249 14251:-2 14256:-2
14262:-3 14264 14272:-2 14274 14276:-2 14278 14289:-2 14291 14293:-2
14299 14302:-1 14304 14306:-3 14308 14310:-4 14312 14314:-4 14316
14318:-3 14320 14322:-3 14323:-3 14325 14327:-3 14339-14349
14354:3 14356 14366:3 14369:3 14370:2 14388:4 14392:3 14403-14406
14409:-3 14411 14413:-3 14415 14417:-1 14445:-3 14447 14449:-2 14451
14453:-1 14467:-3 14469 14471:-2 14488-14494 14501:3 14503 14505:2
14521:4 14522:2 14532:4 14534 14536:3 14550-14553 14562:-3 14564
14566:-2 14568 14598:-3 14600 14602:-1 14605:-3 14607 14609:-3 14611
14613:-2 14618:-2 14619:-1 14620:-1 14626-14632 14637:3 14639 14648:4
14650 14652:3 14654 14669:3 14671 14673:2 14675 14677:4 14680 14698-14701
14706:-2 14708 14710:-3 14723:-3 14725 14727:-2 14754:-3 14756 14758:-3
14775-14783 14790:3 14792 14794:4 14813:3 14825:3 14842-14845 14858:-3
14886:-2 14888:-3 14890 14917-14923 14926:3 14928 14930:1 14951:3 14953
14955:1 14966 14968:1 14980:4 14982 14984:2 14992-15002 15007:-3 15009
15062:-3 15064 15066:-3 15072-15081 15084:5 15086
15110:3 15112 15114:3 15126:3 15128 15151 15156:-3 15158 15160:-2
15166:-3 15168 15170:-1 15173:-3 15175 15178:-3 15180 15198:-3
15219:-4 15221 15226 15228:4 15230 15232:1 15234:4 15239:4 15246:5 15248
15273:4 15275 15277:1 15285-15297 15304:-3 15311:-2 15313 15315:-1
15316:-3 15318 15336:-3 15338 15340:-2 15348:-4 15350 15363:-4 15365
15367:-3 15369 15375-15381 15384:3 15386 15388:1 15397:4 15402:4 15404
15406:2 15410:2 15412:2 15414 15417:5 15419 15421:3 15423 15435:3 15437
15439:2 15447 15456:-3 15458 15471:-3 15473:-1 15487:-3 15489
15500:-4 15502 15504:-2 15525-15534 15540:3 15544:2 15546 15548:2
15556:3 15558 15560:2 15562 15587:3 15589 15591:2 15593:2 15599-15609
15615:-4 15617 15619:-2 15621 15640:-4 15642 15644:-1 15674:-3 15676
15678:-3 15680 15689-15695 15701:3 15712:3 15713:1 15735:3 15737 15739:5
15758-15767 15774:-3 15776 15798:-3 15819 15821:-3 15823
15825:-2 15844-15850 15859:4 15861 15869:2 15871 15873:1 15887:2 15889
15891:2 15893 15895:4 15897 15917 15928:-2 15929 15931:-2 15963:-4
15965 15967:-3 15990-15999 16004:3 16006 16033:2 16035:1 16036:1
16058 16059:-3 16061 16063:-2 16085:-3 16087 16089:-2 16116:-4 16127-16133
16136:4 16138 16140:2 16148:4 16149:2 16151:3 16158:4 16160 16163:3
16165 16167:2 16173:4 16175 16177:3 16179 16198-16207 16220:-2 16222
16224:-2 16256:-3 16258 16260:-3 16271-16284 16287:3 16289 16291:4
16293 16295:1 16312:3 16320:3 16322:1 16332:1 16333:1 16353-16359
16397:-4 16399 16401:-3 16403 16405:-1 16406:-1 16429:-2 16431 16436-16444
16458:3 16460 16462:3 16471:4 16473 16475:2 16478:3 16480 16482:3 16484
16486:2 16493:4 16495 16497:4 16499 16501:1 16509-16522 16551:-3
16553:-1 16555:-1 16593-16623 16626:2 16630:3 16632 16636:4 16639:2
16657:4 16659 16661:2 16676:4 16678 16680:3 16682 16684:4 16689-16692
16697:-3 16719:-3 16721 16723:-2 16725 16727:-4 16729 16736:-3 16738
16740:-1 16744:-3 16746 16748:-3 16764-16770 16773:3 16775 16777:4
16779 16802:3 16804 16805:3 16807 16809:2 16816:3 16818 16820:2
16828:4 16829:3 16831 16839 16844:-4 16846:-2 16848 16850:-2 16852 16854:-1
16859:-3 16861 16866:-3 16868 16870:-2 16872:-3 16874 16890:-3 16892
16898:-3 16900 16902:-1 16916-16919 16922:3 16924 16926:3 16928 16930:3
16932 16937:4 16939 16944:4 16946 16948:3 16958:2 16960 16962:4 16964
16966:3 16968 16976:3 16978 16980:4 16989-16992 16995:-2 16998:-2
17018:-3 17020 17022:-3 17024 17026:-3 17051:-3 17058:-3 17060 17063-17072
17075:3 17077 17079:4 17089:4 17091 17093:1 17095:3 17097 17099:3
17101 17103:3 17105 17131:5 17133 17135:4 17137 17139:3 17141 17143:1
17149 17157:-3 17159 17161:-2 17175:-3 17177 17179:-3 17181 17183:-2
17199:-4 17201 17203:-3 17205 17207:-2 17218:-3 17220 17222:-1 17230-17233
17236:3 17238 17239:4 17249:3 17251 17253:3 17255 17257:3 17259
17271:3 17273 17275:3 17277 17279:3 17281 17283:3 17293:3 17295
17297:4 17303-17306 17314:-3 17316 17318:-3 17330:-2 17332:-3
17344:-2 17346 17348:-4 17350 17352:-1 17366:-3 17367:-2 17379-17382
17387:3 17389 17391:1 17395:3 17397 17399:3 17401 17424:3 17426 17428:1
17441:3 17443 17445:4 17447 17449:2 17456-17459 17464:-3 17466 17468:-1
17497:-3 17499:-3 17501 17503:-1 17507:-3 17509 17511:-2 17527:-3
17529 17531:-4 17533-17536 17540:4 17542 17544:3 17546 17566:4 17568
17570:2 17572 17577:3 17579 17581:2 17590:3 17592 17593:1 17605-17611
17619:-3 17621 17623:-3 17625 17627:-3 17629 17631:-3 17633 17658:-3
17660 17662:-3 17664 17676:-3 17678 17680:-1 17687 17690:3 17692 17694:5
17702:4 17704 17706:4 17708 17710:2 17717:3 17719 17721:4 17723 17729:3
17740:3 17742:3 17750-17755 17763:-3 17765 17767:-1 17790:-3 17791:-2
17794:-3 17796 17798:-3 17800 17816:-3 17818:-3 17820:-3 17828-17834
17837:3 17839 17841:4 17843 17866:3 17868 17870:3 17872 17893:3 17895
17897:3 17902-17905 17910:-3 17912 17914:-3 17916 17940:-3 17941 17943:-1
17974:-4 17976 17978:-3 17982-17988 17993:4 17995 17997:2 18021:4 18023
18025:1 18033:3 18035 18037:3 18039 18041:3 18057-18063 18077:-3 18080:-1
18101:-3 18103 18105:-1 18125-18133 18153-18164 18169:5 18171 18180:3
18182 18184:2 18208:4 18210 18212:3 18225-18231 18236:-3 18238 18240:-4
18241:-3 18243 18245:-3 18247 18249:-1 18261:-3 18263:-2 18286:-3 18288
18290:-3 18292 18311 18316:3 18318 18320:1 18329:3 18331 18340:4 18342
18360:4 18362 18376 18381:-4 18383 18404:-3 18406 18408:-2 18414:-3
18416 18418:-4 18420 18422:-3 18440:-3 18442 18444:-4 18446 18451-18459
18462:3 18464 18466:2 18468 18470:3 18484:5 18486 18488:4 18490 18492:1
18505:5 18507 18509:3 18511 18513:3 18524-18533 18536:-3 18538 18540:-3
18541:-2 18570-18571 18572:-3 18574 18576:-4 18578 18597:-3 18599:-1
18601:-1 18607-18610 18613:3 18615 18617:3 18641:3 18643 18648:3 18650
18654:3 18656 18667:3 18668:4 18670 18672:1 18676-18685 18688:-4 18690
18692:-3 18708:-3 18710 18712:-3 18714 18716:-3 18718
18720:-1 18736:-3 18738 18740:-2 18754:-4 18756 18758:-2 18766-18772
18777:3 18779 18781:3 18783 18785:4 18787 18789:5 18791 18793:1
18803:1 18804:1 18809:4 18811 18824:2 18825:3 18826:3 18839-18842
18845:-3 18847 18849:-4 18865:-1 18866:-3 18868:-1 18879:-3 18881
18885:-3 18887 18889:-3 18891 18912:-2 18914 18916:-3 18918 18920:-2
18925-18928 18937:4 18939 18941:1 18946:4 18948 18950:3 18952 18958:3
18960 18962:4 18964 18983:2 18985 18987:2 18990:5 18992 18994:2 18996
18998:3 19000 19002:2 19009-19012 19015:-4 19017 19019:-3 19021 19023:-3
19040:-3 19042 19044:-1 19054:-4 19055:-1 19065:-2 19067:-2 19068:-3
19073:-4 19075:-2 19081-19084 19093:3 19094:2 19096 19098:2 19122:3
19124 19126:3 19128 19130:2 19144-19178 19219-19269 19277:1 19280:1
19284:4 19286 19288:3 19312:3 19314 19316:2 19331-19335 19348:-3
19350 19352:-2 19354 19356:-1 19359:-3 19361 19363:-1 19365:-2 19377:-1
19379:-2 19382:-3 19384 19388:-3 19390 19392:-2 19394 19396:-1 19418
19421:3 19423 19425:3 19427 19435:3 19437 19440:3 19442 19444:4 19446
19456:3 19458 19466:3 19468 19470:4 19472 19480:3 19482 19484:3 19489
19492:-2 19494 19496:-2 19512:-3 19514 19516:-3 19518 19524:-3 19526
19528:-1 19533:-2 19535 19537:-4 19562:-2 19564 19566:-2 19569-19572
19581:4 19583 19592:3 19594 19596:2 19604:2 19606:2 19626 19629:-2 19631
19633:-3 19646 19648:-3 19650 19660:-2 19662 19664:-3 19666 19682:-3
19684 19686:-2 19706:-1 19707:-3 19710-19713 19734:4 19736 19738:2
19761:4 19763 19765:2 19774-19777 19795:-1 19829:-3 19830:-2 19843:-3
19845 19847:-2 19850-19853 19871:5 19873 19887:3 19889 19891:4 19893
19908:2 19910 19912:3 19918 19942:-3 19944 19946:-1 19959:-3 19961
19963:-4 19965 19996-19999 20004:3 20006 20008:2 20012:4 20014 20016:3
20018 20027:2 20029:3 20033:3 20035 20037:3 20042:4 20044 20046:3 20048
20050:2 20055:3 20057:3 20070-20073 20079:-3 20081 20083:-3 20094:-2
20096 20098:-4 20100 20102:-2 20114:-3 20115 20141:-3 20142:-1 20152
20170:2 20172 20174:3 20176 20182:3 20184 20186:4 20199:3 20201 20203:3
20205 20218-20221 20230:-3 20231:-1 20232:-3 20234:-3 20242:-2 20244
20246:-3 20264:-3 20266 20288-20300 20303:3 20305 20307:1 20325:3 20327
20329:2 20346:2 20348:3 20362-20368 20371:-2 20373 20375:-4 20395:-4
20427:-3 20429 20431:-3 20440 20468:2 20469:3 20471 20477:3 20479
20481:4 20483 20498:3 20500 20502:2 20510-20516 20547:-3 20549 20551:-4
20553 20555:-1 20583:-4 20585 20587:-1 20592-20598 20601:2 20603 20605:3
20607 20623:3 20625 20627:2 20642:3 20644 20646:2 20661-20664 20705:-2
20707 20709:-1 20728:-3 20730 20732:-2 20736-20750 20773:3 20775
20777:3 20791:4 20792:3 20794 20796:3 20809 20821:-3 20823 20825:-1
20834:-4 20836 20838:-3 20863 20865:-2 20867:-2 20882-20885
20890:3 20892 20913:3 20914:2 20931:3 20932:2 20944 20947:-2 20949
20951:-2 20952 20954:-2 20956 20958:-1 20974:-3 20976 20978:-2 20997:-3
20999 21001:-3 21015:-3 21017:-3 21018:-2 21025-21031 21043:3 21045
21047:3 21055:4 21057 21059:2 21061 21081:2 21083:1 21095-21101
21108:-3 21110 21112:-2 21132:-3 21156:-3 21158 21160:-2 21177-21180
21185:2 21187 21216:3 21217:2 21230:4 21238 21244:-2 21246 21248:-2
21250 21254 21256:-4 21258 21273:-3 21275 21277:-3 21279:-1
21290:-3 21292 21294:-2 21296 21298:-2 21302:-4 21304 21306:-2 21308
21310:-1 21316-21322 21329:3 21331 21333:2 21346:3 21348 21350:3 21355:3
21357 21359:3 21361 21370 21372:2 21381:4 21385-21395 21399:-3 21401
21408:-3 21417:-3 21419:-1 21431:-3 21433:-2 21438:-3 21440 21442:-2
21444:-3 21446 21451:-3 21453 21455:-1 21460:-3 21462 21464:-1 21468-21474
21477:4 21479 21481:2 21510:2 21512 21514:3 21516 21518:3 21520 21522:2
21541-21547 21556 21559:-3 21561-21583 21601:-1 21603 21605:-1 21613:-3
21623-21646 21651:3 21653 21655:2 21657 21670:3 21672 21674:3 21676
21678:2 21684:3 21686 21693:4 21695 21697:3 21700:4 21702 21704:2
21706 21719-21722 21729:-2 21736:-2 21738:-2 21740 21742:-2 21744:-2
21774:-4 21776:-1 21793-21796 21811:3 21813 21815:3 21817 21819:3
21847:3 21849 21851:3 21853-21860 21865:-3 21867 21869:-3 21871 21873:-3
21901:-3 21903 21905:-3 21907 21930:-2 21932 21934:-3 21936 21942-21948
21955:3 21957 21959:2 21961 21984:3 21986 21988:3 21990 21992:2 22013-22019
22073-22092 22099:5 22101 22103:3 22105 22119:3 22121 22123:3 22125
22158-22164 22169:-3 22171 22173:-3 22185:-3 22187 22189:-3 22191
22193:-2 22195 22197:-3 22215:-3 22217 22219:-2 22221 22223:-2 22244:-2
22246 22248:-2 22251-22254 22268:3 22270 22272:4 22274 22283:4 22285
22287:2 22291:4 22293 22295:3 22309:3 22311 22313:4 22319 22329:1
22334:-3 22353:-3 22355:-1 22376:-3 22383:-3 22385 22387:-3
22390-22396 22399:3 22401 22403:4 22410:3 22412 22414:4 22420:2 22422
22424:1 22427:4 22429 22431:3 22433 22444:2 22446 22448:2 22456:2 22458
22460:4 22462 22468-22471 22487:-3 22489 22491:-3 22493 22505:-3 22507
22509:-3 22511 22513:-3 22515 22526:-2 22528:-1 22544:-3
22552-22555 22567:3 22569 22590:3 22592 22599:3 22601 22603:2 22613-22624
22639:-4 22641 22643:-2 22645 22647:-2 22649 22651:-3 22653 22654:-2
22656 22658:-3 22689:-4 22691 22693:-4 22705-22711 22714:3 22716 22718:3
22727:3 22729 22731:4 22733 22746:3 22748 22750:3 22752 22754:4 22756
22769:3 22770:1 22774-22777
"""


def parse_layout(spec):
    layout = {}
    for item in spec.split():
        bounds, colon, count = item.partition(":")
        lo, dash, hi = bounds.partition("-")
        first = int(lo)
        last = int(hi) if dash else first
        trim = int(count) if colon else 0
        if last < first or (colon and (dash or not trim)):
            raise ValueError(f"invalid layout entry: {item}")
        for n in range(first, last + 1):
            if n in layout:
                raise ValueError(f"duplicate layout entry for source row {n}")
            layout[n] = trim
    return layout


# Here even a single whitespace field straddles the gutter.
PRICKE_RIGHT_MARGIN = {
    5293: "i^^^i^!", 6763: "The devil passes", 10990: "sung^0hril57°ung",
    15817: "christ reproaches", 17320: "wlcked for evei'", 20861: "in the brightness",
    21252: "wiii give an im-", 22362: "And foul atendhj", 22545: "must s° togetber",
}
# The scan reads these verse fragments below the bottom margin of the page.
MOVE_AFTER = {5572: 5527, 5573: 5527, 5574: 5527, 6625: 6582, 6626: 6582,
              11227: 11198, 11228: 11198, 18122: 18077}
SPLIT_NUMBERS = {5593, 5727, 6798, 14378, 15260, 17682, 21147, 22574}
VERSE_NUMBER = re.compile(r"(?=[^ ]*\d)[(£.]?[0-9GgCSIlOodQb.,\]]{2,6}")


def pricke(rows):
    layout = parse_layout(PRICKE_LAYOUT)
    for n, raw in sorted(rows, key=lambda row: (MOVE_AFTER.get(row[0], row[0]), row[0])):
        trim = layout.get(n)
        if trim == 0 or not raw.strip():
            continue
        s = compact(raw)
        if n in PRICKE_RIGHT_MARGIN:
            s = cut_at(s, PRICKE_RIGHT_MARGIN[n], False)
        words = s.split()
        if trim:
            if abs(trim) > len(words):
                raise ValueError(f"pricke: impossible column trim on source row {n}: {raw!r}")
            words = words[trim:] if trim > 0 else words[:trim]
        if n in SPLIT_NUMBERS:
            del words[:2]
        elif words and (VERSE_NUMBER.fullmatch(words[0])
                        or words[0] in {"4", "8", "GOO", "Mb4"}):
            del words[0]
        if words:
            yield n, " ".join(words)


# Layout codes apply to *nonblank* OCR rows in each inclusive physical range:
# . = keep, - = drop; a..z trim 1..26 fields on the left, A..Z on the right.
# A decimal suffix repeats a code; .* and -* cover an entire uniform range.
# On p. 1 keep the prose instruction before the rhymed invocation and the
# autograph ownership paragraph. On p. 5 omit the lineated verse "bis boC is
# y write ..." although Morris notes it is written continuously in the MS.
AY_OPEN_LAYOUT = """
9456-9456 C
9457-9459 -*
9461-9463 .*
9731-9733 -*
9735-9748 CDD.B-C..
9750-9779 -*
9781-9790 C-.5-
"""

# These quotations are inside the body column, not in Morris's apparatus.
# Keep the Kentish words on either side, including on the same printed row.
AY_QUOTATIONS = {
    18049: "Pater nosier", 18051: "qui es in celts.",
    18192: "sanctijicehvc noinen tiuim..", 18196: "scmctificetav noinen tuuiw",
    18295: "sancti/icetuv nomen", 18296: "tmim.",
    18302: "Adiieniad rec/num fuum.", 18389: "Adueniad regnum. tuum.",
    18418: "Fiat uoluwtas tua I sicut in celo tS* {71 terra,",
    18492: "Pcoism nostruvo. cotidianum da nobis hodle.",
    18755: "deoitonous nosivis.",
    18977: r"Et 716 iios inducas in temptacione\'\\.",
    18992: "Et ne nos inducas in tem2:)tacionem..",
    19113: "Sed libera nos a malo I amen.", 19158: "Sed libera nos a malo. amen.",
    20157: "' Man may longe bis lyues wene / and", 20238: "zenne aquench.'",
    23984: r"q meditat\x% sum cwm co[?'](ie meo ^ excercehar",
    24046: "Qid lolt confiteri", 24107: "Non tardea conueTti ad dominmn neque",
    24112: "6f in tempore uindicte perdet te.",
}
AY_QUOTE_ROWS = {18751, 23985, 24047, 24048, 24108}


def ayenbite_columns(rows):
    remaining = {n: raw.split() for n, raw in rows if raw.strip()}
    first, last = min(remaining), max(remaining)
    specs = [AY_OPEN_LAYOUT]
    if first > 9465:
        for part in ("early", "middle", "late", "end"):
            path = Path(__file__).with_name(f"ayenbite_layout_{part}.txt")
            specs.append(path.read_text(encoding="utf-8"))
    previous = 0
    for spec in specs:
        for record in spec.splitlines():
            record = record.partition("#")[0].strip()
            if not record:
                continue
            bounds, codes = record.split(None, 1)
            lo, hi = map(int, bounds.split("-"))
            if hi < lo or lo <= previous:
                raise ValueError(f"ayenbite: out-of-order layout range {bounds}")
            previous = hi
            if hi < first or lo > last:
                continue
            numbers = [n for n in range(lo, hi + 1) if n in remaining]
            codes = "".join(codes.split())
            if codes in (".*", "-*"):
                codes = codes[0] * len(numbers)
            elif re.fullmatch(r"(?:[a-zA-Z.-][0-9]*)+", codes):
                codes = re.sub(r"([a-zA-Z.-])([0-9]+)", lambda m: m[1] * int(m[2]), codes)
            else:
                raise ValueError(f"ayenbite: invalid layout codes in {bounds}: {codes!r}")
            if len(codes) != len(numbers):
                raise ValueError(f"ayenbite: {bounds} maps {len(codes)} rows, "
                                 f"found {len(numbers)} nonblank rows")
            for n, code in zip(numbers, codes):
                words = remaining.pop(n)
                if code == "-" or n in AY_QUOTE_ROWS or 20157 < n < 20238:
                    continue
                if code != ".":
                    count = ord(code.lower()) - ord("a") + 1
                    if count >= len(words):
                        raise ValueError(f"ayenbite: impossible column trim {code} at row {n}")
                    words = words[count:] if code.islower() else words[:-count]
                s = " ".join(words)
                if n in AY_QUOTATIONS:
                    before, quoted, after = s.partition(AY_QUOTATIONS[n])
                    if not quoted:
                        raise ValueError(f"ayenbite: missing quotation at source row {n}")
                    s = before + after
                yield n, s
    if remaining:
        raise ValueError(f"ayenbite: unmapped source row {min(remaining)}")


def ayenbite(rows):
    # P. 204: OCR displaced "bye]) Jje vif gates ... dieuel" below the line
    # it introduces ("gejj in ofte ..."). Reorder before joining broken words.
    return sorted(ayenbite_columns(rows), key=lambda row: 26832 if row[0] == 26839 else row[0])


EDITORIAL = re.compile(r'\[(?:(?:blank|gap)\s+in\s+(?:MS|Jf\$)\.[~"\']*(?:\]|\\)'
                       r'|No\.[^\]\n]*\])', re.I)
# An unpaired [ or ] is often a misread letter, especially in Liber.
RESTORATION = re.compile(r"\[([^\W\d_]+(?:[ -][^\W\d_]+)*|&)\]")
# Note calls in Austin run from 1 to 13. Zero in 'vpp0', and the '30'
# in '30 coynes', for example, are not calls. Do not normalize OCR glyphs.
CALL = re.compile(r"(?<![\d<])(?:1[0-3]|[1-9])(?!\d)")


def austin_call(m):
    # Don't remove an OCR letter inside a word (e.g. "er4o").
    i, j = m.span()
    if m.string[i-1:i].isalpha() and m.string[j:j+1].isalpha():
        return m[0]
    return ""


def brackets(rows, harley):
    rows = list(rows)
    s = "\n".join(text for _, text in rows)
    s = EDITORIAL.sub(lambda m: "\n" * m[0].count("\n"), s)
    if harley:
        # Detached completions, not split thorns. Two closing brackets in
        # this scan have been read as j. No change to unbracketed spelling.
        s = re.sub(r"\bf *\[orth(?:\]|j(?=\.))", "forth", s)
        s = s.replace("stray [ne]", "strayne")
        # Whole-word editorial supplies, including parallel-witness readings.
        for supplied in ("[& caste]", "[Safroun]", "[and hew hit]", "[and the]",
                         "[the fete]", "[and loke]", "[cast it]", "[on a spitte ;]",
                         "[hit to]", "[togedrys]", "[pare]", "[ttony]", "[thy]3",
                         "[of]6", "[pecys] l", "[take]5", "[salt] 2", "[serue] 10",
                         "[in] 5"):
            s = s.replace(supplied, "")
        # One of the longer additions crosses a page; its last 'l' is note 1.
        for start, end in (("[in a vessell", "buille it]"),
                           ("[a litel, and cast ther-to", 'y-nogn" .] l'),
                           ("[& lete buille to-gedrys", "& cast therto]")):
            pattern = re.escape(start) + r".*?" + re.escape(end)
            s = re.sub(pattern, lambda m: "\n" * m[0].count("\n"), s, flags=re.S)
    return zip((n for n, _ in rows), RESTORATION.sub(r"\1", s).split("\n"))


def reading_lines(rows, name):
    harley = name.startswith("harley")
    lines = []
    for n, s in brackets(rows, harley):
        if harley:
            # On the torn spread, "1<3*v", "anr1" and "co%n8" are
            # damaged text, not notes. Don't guess their readings.
            if n not in (5306, 5320, 5374):
                s = CALL.sub(austin_call, s)
            s = re.sub(r"(?<!\S)\*(?=\s|$)", "", s)
        elif name == "libercure":
            # Morris's calls are mostly quotes, carets and stars, not digits.
            s = re.sub(r"(?<=[^\W\d_])[1-9]\d*(?!\w)", "", s)
            s = re.sub(r""" *['*^]+(?=[,;.?! ]|$)""", "", s)
            if s.startswith("♦ "):
                s = s[2:]
        elif name == "ayenbite":
            # A final 3 here is usually yogh (e.g. "yze3"), not note 3.
            # Do not strip it, or the 3 inside such words as "ri3t".
            s = re.sub(r"(?<=[^\W\d_])[12](?!\w)|(?<=[,;.?!])[12](?!\w)", "", s)
            s = re.sub(r"(?<= )[12](?=[\s,;.?!]|$)", "", s)
        else:
            # Morris's calls occur before or after punctuation, attached or
            # spaced ("W[h]as 1 myght"). Digits inside OCR words are not calls.
            s = re.sub(r"(?<=[^\W\d_])[1-4](?!\w)|(?<=[,;.?!])[1-4](?!\w)", "", s)
            s = re.sub(r"(?<= )[1-4](?=[\s,;.?!]|$)", "", s)
        s = compact(s)
        if not s or not any(c.isalpha() for c in s):
            continue
        if lines and re.search(r"[^\W_]-$", lines[-1]):
            first, _, s = s.partition(" ")
            lines[-1] = lines[-1][:-1] + first
        if s:
            lines.append(s)

    # Work on original, case-sensitive whitespace tokens. Keep the position
    # of the first token of a pair, even for a split across a printed line.
    result = [[] for _ in lines]
    pending = None
    for i, line in enumerate(lines):
        for word in line.split():
            if pending is not None and word[0].islower():
                result[pending][-1] = "þ" + word
                pending = None
            else:
                result[i].append(word)
                pending = i if word in ("f", "p") else None
    return [" ".join(words) for words in result if words]


def extract(name, source_lines):
    result = []
    markers = []
    for open_row, opening, inclusive, close_row, closing in SPANS[name]:
        start = locate(source_lines, opening)
        # "NOTES." is unique up to the end of the text, not in the apparatus.
        search_lines = (source_lines[:close_row] if name == "ayenbite" and closing == AY_END
                        else source_lines)
        end = locate(search_lines, closing, after=start + 1)
        if (start + 1, end + 1) != (open_row, close_row):
            raise ValueError(f"{name}: markers at rows {start + 1}, {end + 1}, "
                             f"expected {open_row}, {close_row}; not the mapped OCR")
        first = start if inclusive else start + 1
        rows = enumerate(source_lines[first:end], start=first + 1)
        if name == "pricke":
            body = pricke(rows)
        elif name == "libercure":
            body = liber(rows)
        elif name == "ayenbite":
            body = ayenbite(rows)
        else:
            body = austin(rows, name)
        result.extend(reading_lines(body, name))
        markers.append(f"Start ({'include' if inclusive else 'exclude'}), "
                       f"source line {open_row}: {opening}")
        markers.append(f"End (exclude), source line {close_row}: {closing}")
    return result, markers


def report_section(name, lines, markers):
    if len(lines) < 30:
        raise ValueError(f"{name}: only {len(lines)} output lines; cannot sample 30")
    sample = heapq.nsmallest(30, range(len(lines)),
                             key=lambda i: hashlib.sha256(str(i).encode("ascii")).digest())
    return [f"{name} ({SOURCE[name]})", *markers, f"Lines: {len(lines)}",
            f"Tokens: {sum(len(s.split()) for s in lines)}", "Sample (output line<TAB>text):",
            *(f"{i + 1}\t{lines[i]}" for i in sorted(sample))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--indir", type=Path, default=Path("input"))
    parser.add_argument("--outdir", type=Path, default=Path("out"))
    args = parser.parse_args()
    try:
        sources = {f: (args.indir / f).read_text(encoding="utf-8").split("\n")
                   for f in dict.fromkeys(SOURCE.values())}
        texts = {}
        report = ["Tokens count whitespace-separated fields in the saved reading text.",
                  "Sample: lowest 30 SHA-256 digests of the ASCII decimal, zero-based "
                  "output line index; displayed in output order with one-based line numbers."]
        for name in SPANS:
            lines, markers = extract(name, sources[SOURCE[name]])
            texts[name + ".txt"] = lines
            report.append("")
            report.extend(report_section(name, lines, markers))
        texts["report.txt"] = report
        args.outdir.mkdir(parents=True, exist_ok=True)
        for filename, lines in texts.items():
            (args.outdir / filename).write_text("\n".join(lines) + "\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
