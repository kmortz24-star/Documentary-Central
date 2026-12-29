"""Conservative subject refinement and discovery preview."""
import argparse, datetime as dt, gzip, json, random, re, math
from pathlib import Path
from scan_documentaries import ROWS as ORIGINAL_ROWS, normalize, matches

# More specific evidence gates; do not allow a single incidental generic tag.
MERGE={"paranormal":"conspiracies-mysteries","health-medicine":"mind-human-behavior","adventure-survival":"disasters"}
NAMES={"conspiracies-mysteries":"Mysteries, Conspiracies & Paranormal","mind-human-behavior":"Mind, Body & Medicine","disasters":"Disasters, Adventure & Survival"}
ROWS=[(k,NAMES.get(k,n),terms) for k,n,terms in ORIGINAL_ROWS if k not in MERGE]
PRIMARY={k for k,_,_ in ROWS[:11]}
GATES={
"serial-killers":"serial killer|serial murder|serial killings|serial murderer|serial killing",
"cold-cases":"cold case|unsolved case|unsolved murder|unsolved mystery|missing person|missing child|missing woman|missing man|disappearance|missing people",
"cults-scams-crime":"true crime|crime documentary|criminal investigation|murder investigation|serial killer|cult|fraud|scam|heist|con artist|wrongful conviction|organized crime|drug cartel|criminal justice|crime investigation|homicide|criminal case|murder case",
"conspiracies-mysteries":"conspiracy theory|conspiracy theories|government cover up|government secrets|secret society|unexplained phenomenon|unsolved mystery|ufo|uap|historical mystery|historical mysteries|cover up",
"paranormal":"paranormal|haunted house|haunting|ghost hunting|ghost hunter|ghost story|ghost stories|supernatural phenomenon|cryptid|ufology|ufo|uap|alien encounter|bigfoot|poltergeist",
"mind-human-behavior":"psychology|human behavior|human behaviour|neuroscience|cognition|consciousness|social experiment|human mind|mental health documentary|brain documentary|psychological documentary|psychology documentary|anxiety disorders|brain works|psychological experiment|psychiatry",
"science-engineering":"science documentary|science and technology|engineering|invention|physics|chemistry|mathematics|robotics|artificial intelligence|computer science|manufacturing|scientific discovery|scientific research|science education|scientist|science experiment|technology documentary|how it s made",
"space-universe":"astronomy|space exploration|outer space|solar system|astronaut|nasa|cosmos|black hole|spacecraft|galaxy|planetary science|astrophysics|space travel|space documentary|space mission|space program|cosmic",
"nature-wildlife":"wildlife documentary|nature documentary|animal documentary|natural history|wildlife|marine life|ecosystem|biodiversity|conservation|animal behavior|paleontology|dinosaur|dinosaurs|ocean life|animal kingdom|sea animals|nature series",
"ancient-history":"ancient history|archaeology|archeology|ancient egypt|ancient rome|ancient greece|ancient civilization|ancient world|pyramid|medieval|historical artifact|ancient civilization|ancient history documentary|ancient ruins|roman empire|ancient civilizations|ancient mysteries",
"modern-history-war":"world war|military history|holocaust|cold war|vietnam war|historical event|modern history|historical archive|history documentary|war documentary|civil war|war history|historical documentary|civil rights movement|historical footage",
"disasters":"earthquake|tsunami|volcanic eruption|hurricane|plane crash|aviation accident|shipwreck|nuclear accident|industrial accident|wildfire|natural disaster|disaster documentary|disaster investigation|aviation disaster|flood disaster|catastrophic accident|volcanic disaster",
"biography":"biography|biographical documentary|biographic documentary|life story|autobiography|memoir|biographical|portrait of",
"adventure-survival":"mountaineering|mountain climbing|rock climbing|survival story|survival documentary|polar expedition|trekking|extreme sports|adventure documentary|expedition documentary|arctic expedition|antarctic expedition|outdoor adventure|mountain expedition|solo expedition|exploration documentary",
"society-culture":"social issues|social inequality|social documentary|social cultural documentary|social and cultural documentary|cultural documentary|human rights|immigration|poverty|subculture|racial discrimination|racism|social commentary|cultural identity|political documentary|social justice|social movement",
"health-medicine":"medical documentary|medicine|medical science|disease|surgery|public health|pandemic|epidemic|nutrition|cancer|healthcare|medical research|medical investigation|medical condition|medical treatment",
"sports":"sports documentary|sports team|athlete|football|basketball|baseball|soccer|boxing|olympics|tennis|motor racing|wrestling|cycling|sports",
"music-entertainment":"music documentary|musician|music concert|concert film|rock band|hip hop|filmmaking|film industry|performing arts|entertainment industry|actor|singer|behind the scenes|music",
"food-travel":"food documentary|cooking|culinary|chef|restaurant|tourism|gastronomy|cuisine|road trip|travel documentary|travel show|travel series|travelogue",
"business-money":"financial crisis|stock market|financial fraud|economics|entrepreneur|corporation|capitalism|banking|wall street|economic history|business documentary|finance|corporate fraud|economic documentary|financial documentary"
}
GATES["mind-human-behavior"]+="|human psychology|psychological|psychological research|psychological study|neuropsychology|behavioral science|behavioural science|human brain|brain research|brain function|human cognition|cognitive science|mental illness|mental health|psychotherapy|psychologist|psychiatrist|behavioral psychology|human nature|human emotions|decision making|social psychology|human consciousness|mindfulness|human intelligence"
GATES["adventure-survival"]+="|jungle survival|wilderness survival|struggle for survival|survival expedition|mountain expedition|ocean expedition|search and rescue|solo journey"
GATES["ancient-history"]+="|ancient civilization|egyptology|archaeological excavation|ancient egyptian|roman history|ancient empires|ancient temples|archaeological discoveries"
GATES["disasters"]+="|air crash|aircraft crash|rescue operation|catastrophic event|disaster recovery|maritime disaster|environmental disaster"
GATES["cults-scams-crime"]+="|pyramid scheme|financial crime|criminal documentary"
GATES["business-money"]+="|pyramid scheme|hedge fund|financial markets|corporate scandal"
GATES["mind-human-behavior"]+="|human brain|cognitive psychology|human nature|behavioral science|human intelligence"
GATES["health-medicine"]+="|human body|human anatomy|human physiology|medical discoveries|human biology|medicine documentary"
GATES["serial-killers"]+="|serial killings|serial killers|serial murderers"
GATES["cold-cases"]+="|missing persons|missing children|unsolved crimes|cold cases|missing persons case"
GATES["ancient-history"]+="|ancient cultures|ancient civilizations|archaeologist|archaeologists|ancient ruins|ancient monument"
GATES["science-engineering"]+="|science|scientific innovation|engineering marvel|engineering marvels|technology|engineering project"
GATES["food-travel"]+="|travel|food culture|food history|food science"
GATES["business-money"]+="|business|economic policy|corporate crime|financial scandal"
GATES["adventure-survival"]+="|survival|exploration|expedition|mountaineer"
OVERRIDES={
"tt0069090":(["music-entertainment"],["ancient-history"]),
"tt3762912":(["business-money","cults-scams-crime"],["ancient-history","health-medicine"]),
"tt32493765":(["nature-wildlife"],["disasters","ancient-history"]),
"tt8420184":(["sports"],["music-entertainment"]),
"tt15384346":(["music-entertainment"],["cults-scams-crime","conspiracies-mysteries"]),
"tt21340412":(["nature-wildlife"],["mind-human-behavior"]),
"tt11937680":(["nature-wildlife"],["adventure-survival"]),
"tt5929776":(["nature-wildlife","society-culture"],["disasters"]),
"tt9098872":(["adventure-survival","disasters"],[]),
"tt34058121":(["adventure-survival","disasters"],[]),
"tt0145046":(["modern-history-war","adventure-survival","biography"],["disasters"]),
"tt14055432":(["health-medicine","cults-scams-crime"],["conspiracies-mysteries"]),

"tt35237771":(["nature-wildlife"],["paranormal"]),
"tt0081846":(["science-engineering","space-universe"],["modern-history-war","adventure-survival","food-travel"]),
"tt6769208":(["nature-wildlife"],["science-engineering","adventure-survival"]),
"tt10324164":(["nature-wildlife"],["ancient-history"]),
"tt5895028":(["society-culture","modern-history-war"],["conspiracies-mysteries","cults-scams-crime"]),
"tt3674140":(["biography","society-culture"],["cults-scams-crime","disasters","nature-wildlife"]),
"tt0085809":(["society-culture"],["disasters","science-engineering","nature-wildlife"]),
"tt12987894":(["cults-scams-crime"],["cold-cases"]),
"tt4299972":(["cults-scams-crime","cold-cases"],["conspiracies-mysteries"]),
"tt10810430":(["mind-human-behavior"],[]),
}
SCRIPTED_TRUE_STORY_CROSSOVERS={"tt4301160":("serial-killers","cults-scams-crime")}
EDITORIAL_FIT={
"tt4301160":["serial-killers","cults-scams-crime"],
"tt10081386":["serial-killers","cults-scams-crime"],
"tt1066032":["serial-killers","cults-scams-crime","mind-human-behavior"],
"tt1692535":["serial-killers","cults-scams-crime"],
"tt2860762":["cults-scams-crime"],
"tt0247882":["cults-scams-crime"],
"tt4374302":["cults-scams-crime","mind-human-behavior"],
}
EDITORIAL_BOOST={
"serial-killers":{"tt10081386":1.15,"tt1066032":.65,"tt1692535":.55},
"cults-scams-crime":{"tt10081386":.75,"tt0247882":.8,"tt5489746":.55,"tt0423652":.45,"tt4189570":.4,"tt2860762":.35},
"mind-human-behavior":{"tt1066032":.4,"tt4374302":.35},
}
EXCLUDE={"tt13650480","tt6323306","tt45368240","tt0484855"}
# Second pass through actual weekly catalogs (including deeper ranks).
QC_SUBJECTS=json.loads("{\"batman unmasked the psychology of the dark knight\":[[\"music-entertainment\"],[\"mind-human-behavior\",\"science-engineering\"]],\"american the bill hicks story\":[[\"music-entertainment\",\"biography\"],[\"conspiracies-mysteries\"]],\"whispers in the woods\":[[\"nature-wildlife\"],[\"mind-human-behavior\",\"disasters\"]],\"life on our planet\":[[\"nature-wildlife\"],[\"disasters\"]],\"into the inferno\":[[\"science-engineering\",\"disasters\"],[\"ancient-history\"]],\"tie xi qu west of the tracks\":[[\"society-culture\",\"business-money\"],[\"disasters\"]],\"the times of harvey milk\":[[\"modern-history-war\",\"biography\",\"society-culture\"],[\"business-money\"]],\"cold case files\":[[\"cold-cases\",\"cults-scams-crime\"],[\"science-engineering\",\"conspiracies-mysteries\"]],\"top secret ufo projects declassified\":[[\"conspiracies-mysteries\"],[\"cults-scams-crime\",\"science-engineering\",\"space-universe\"]],\"the age of disclosure\":[[\"conspiracies-mysteries\"],[\"science-engineering\",\"space-universe\"]],\"above majestic\":[[\"conspiracies-mysteries\"],[\"science-engineering\",\"space-universe\",\"ancient-history\"]],\"ancient extraterrestrials aliens and ufos before the dawn of time\":[[\"conspiracies-mysteries\"],[\"ancient-history\",\"science-engineering\",\"space-universe\"]],\"ren faire\":[[\"society-culture\",\"business-money\"],[\"ancient-history\"]],\"roman empire\":[[\"ancient-history\"],[\"modern-history-war\"]],\"the volcano rescue from whakaari\":[[\"disasters\"],[\"modern-history-war\"]],\"solar system\":[[\"space-universe\",\"science-engineering\"],[\"disasters\"]],\"the planets\":[[\"space-universe\",\"science-engineering\"],[\"disasters\"]],\"unknown cosmic time machine\":[[\"space-universe\",\"science-engineering\"],[\"disasters\"]],\"return to space\":[[\"space-universe\",\"science-engineering\"],[\"disasters\"]],\"mars inside spacex\":[[\"space-universe\",\"science-engineering\"],[\"disasters\"]],\"march of the penguins 2 the next step\":[[\"nature-wildlife\"],[\"disasters\"]],\"tiny creatures\":[[\"nature-wildlife\"],[\"disasters\"]],\"the living desert\":[[\"nature-wildlife\"],[\"disasters\"]],\"ai weiwei never sorry\":[[\"biography\",\"society-culture\"],[\"disasters\"]],\"freefall a reckoning for boeing\":[[\"disasters\",\"business-money\"],[\"food-travel\"]],\"musk\":[[\"biography\",\"business-money\"],[\"food-travel\",\"space-universe\"]],\"wandering stars\":[[\"music-entertainment\",\"biography\"],[\"cults-scams-crime\"]],\"an unreal dream the michael morton story\":[[\"cults-scams-crime\"],[\"serial-killers\"]],\"agatha christie lucy worsley on the mystery queen\":[[\"biography\",\"music-entertainment\"],[\"cold-cases\"]],\"drain the bermuda triangle\":[[\"conspiracies-mysteries\",\"science-engineering\"],[\"cold-cases\"]],\"secrets of the bermuda triangle\":[[\"conspiracies-mysteries\"],[\"cold-cases\"]],\"the business of drugs\":[[\"business-money\",\"cults-scams-crime\"],[\"science-engineering\"]],\"root of all evil\":[[\"society-culture\"],[\"science-engineering\"]],\"hail satan\":[[\"society-culture\"],[\"science-engineering\"]],\"bombshell the hedy lamarr story\":[[\"biography\",\"science-engineering\",\"music-entertainment\"],[\"mind-human-behavior\"]],\"fastball\":[[\"sports\",\"science-engineering\"],[\"mind-human-behavior\"]]}")
QC_MUST_DENY=set(json.loads("[\"batman unmasked the psychology of the dark knight\",\"what we left behind looking back at star trek deep space nine\",\"ghost hunters international\",\"ghost adventures\",\"john candy i like me\",\"chivas the movie\",\"wandering stars\"]"))
QC_MUST_ANCHORS=set(json.loads("[\"tt10810430\",\"tt6439562\",\"tt21062540\",\"tt21819228\",\"tt13651632\",\"tt1966604\",\"tt21059520\",\"tt4257858\",\"tt6792200\",\"tt12987894\",\"tt13150630\",\"tt1832668\",\"tt11790780\",\"tt14734548\",\"tt9098872\",\"tt11464826\",\"tt11668320\",\"tt0875695\"]"))
def apply_subject_review(x,scores):
    title=normalize(x["title"]).strip()
    add,remove=QC_SUBJECTS.get(title,([],[]))
    for k in remove:scores.pop(k,None)
    for k in add:scores[k]={"fit":15,"evidence":["second editorial review"]}
    if title=="ancient apocalypse" and "graham hancock" in normalize(x.get("overview","")):
        scores.pop("ancient-history",None)
        scores["conspiracies-mysteries"]={"fit":15,"evidence":["speculative history subject"]}
    return scores
def refine(x):
    if x["id"] in SCRIPTED_TRUE_STORY_CROSSOVERS:
        x["editorial_kind"]="scripted true-story crossover"
        return {k:{"fit":15,"evidence":["explicit editorial true-story crossover"]} for k in SCRIPTED_TRUE_STORY_CROSSOVERS[x["id"]]}
    kw=[normalize(k) for k in x.get("keywords",[])]
    title=normalize(x["title"]); overview=normalize(x.get("overview",""))
    scores={}
    for key,terms in GATES.items():
        fit=0; evidence=[]
        for term in terms.split("|"):
            points=(5 if any(matches(term,k) for k in kw) else 0)+(4 if matches(term,title) else 0)+(2 if matches(term,overview) else 0)
            if points: fit+=points;evidence.append(term)
        # Permit a clear single subject phrase in the title/keywords or repeated
        # overview evidence. Generic one-word synopsis mentions still do not qualify.
        if fit>=4 or (fit>=2 and any(len(t.split())>=2 for t in evidence) and key not in {"biography","sports","music-entertainment"}):
            scores[key]={"fit":fit,"evidence":evidence}
    if "nature-wildlife" in scores and "ancient-history" in scores and any(matches(t," ".join(kw)+overview+title) for t in ("dinosaur","dinosaurs","paleontology")) and not any(matches(t," ".join(kw)+title) for t in ("archaeology","archeology","ancient civilization")):
        scores.pop("ancient-history",None)
    # A generic overview phrase is weaker than specific subject metadata.
    for key,generic in {
        "business-money":{"business","finance","corporation"},
        "food-travel":{"travel","food"},
        "adventure-survival":{"survival","exploration","expedition"},
        "science-engineering":{"science","technology"},
    }.items():
        if key in scores and set(scores[key]["evidence"]) <= generic and scores[key]["fit"]<5:scores.pop(key,None)
    # Suppress incidental context and ambiguous keyword phrases.
    tags=" ".join(kw)
    if matches("pyramid scheme",tags):scores.pop("ancient-history",None)
    if any(matches(t,tags) for t in ("concert film","music concert","live performance")) and not any(matches(t,tags) for t in ("archaeology","archeology","ancient history")):scores.pop("ancient-history",None)
    if any(matches(t,tags) for t in ("making of","based on tv series","behind the scenes")) and not any(matches(t,tags) for t in ("true crime","crime documentary","criminal investigation")):scores.pop("cults-scams-crime",None)
    if "sports" in scores and set(scores.get("music-entertainment",{}).get("evidence",[])) <= {"behind the scenes","actor","music"}:scores.pop("music-entertainment",None)
    if any(matches(t,tags) for t in ("animal psychology","animal intelligence","animal behavior","animal behaviour")) and not any(matches(t,tags) for t in ("human psychology","human behavior","human behaviour","human brain")):scores.pop("mind-human-behavior",None)
    add,remove=OVERRIDES.get(x["id"],([],[]))
    for key in remove:scores.pop(key,None)
    for key in add:scores[key]={"fit":max(12,scores.get(key,{}).get("fit",0)),"evidence":["editorial review"]}
    # Explicit title-level corrections from the actual preview. Exact title only.
    corrections={
        "the three deaths of marisela escobedo":(["cults-scams-crime"],[]),
        "dear zachary a letter to a son about his father":(["cults-scams-crime"],["mind-human-behavior"]),
        "the cove":(["nature-wildlife","society-culture"],[]),
        "earthlings":(["nature-wildlife","society-culture"],[]),
        "for sama":(["modern-history-war","society-culture"],[]),
        "citizenfour":(["society-culture","conspiracies-mysteries"],[]),
        "human":(["society-culture"],[]),
        "samsara":(["society-culture"],[]),
        "ancient aliens":(["conspiracies-mysteries"],["ancient-history"]),
        "the universe":(["space-universe","science-engineering"],["food-travel"]),
        "life on our planet":(["nature-wildlife"],["disasters"]),
        "searching for sugar man":(["music-entertainment","biography"],["business-money"]),
        "jodorowsky s dune":(["music-entertainment"],["business-money"]),
        "hearts of darkness a filmmaker s apocalypse":(["music-entertainment"],["business-money","disasters"]),
        "never sleep again the elm street legacy":(["music-entertainment"],["business-money","paranormal"]),
        "blackfish":(["nature-wildlife","society-culture"],["mind-human-behavior"]),
        "seaspiracy":(["nature-wildlife","society-culture"],["disasters"]),
        "frozen planet":(["nature-wildlife"],["adventure-survival"]),
        "a perfect planet":(["nature-wildlife"],["science-engineering"]),
        "the green planet":(["nature-wildlife"],["science-engineering"]),
        "life":(["nature-wildlife"],["science-engineering"]),
        "an honest liar":(["biography","mind-human-behavior"],["paranormal"]),
        "the mind explained":(["mind-human-behavior","science-engineering"],[]),
        "inside the mind of a cat":(["nature-wildlife"],["mind-human-behavior"]),
        "the crime of the century":(["cults-scams-crime","health-medicine"],["conspiracies-mysteries"]),
    }
    # Targeted corrections identified in the published top-50 catalog audit.
    corrections.update({
        "still a michael j fox movie":(["biography","mind-human-behavior"],[]),
        "cobain montage of heck":(["music-entertainment","biography"],["mind-human-behavior"]),
        "robin williams come inside my mind":(["music-entertainment","biography"],["mind-human-behavior"]),
        "life itself":(["biography","music-entertainment"],["mind-human-behavior","business-money"]),
        "val":(["biography","music-entertainment"],["mind-human-behavior","business-money"]),
        "sly":(["biography","music-entertainment"],["business-money"]),
        "spielberg":(["biography","music-entertainment"],["business-money"]),
        "the pixar story":(["music-entertainment"],["business-money"]),
        "side by side":(["music-entertainment"],["business-money"]),
        "burden of dreams":(["music-entertainment"],["business-money"]),
        "qt8 the first eight":(["music-entertainment"],["business-money"]),
        "the sparks brothers":(["music-entertainment","biography"],["business-money"]),
        "78 52":(["music-entertainment"],["business-money"]),
        "s is for stanley":(["music-entertainment","biography"],["business-money"]),
        "making the shining":(["music-entertainment"],["business-money"]),
        "five came back":(["music-entertainment","modern-history-war"],["business-money"]),
        "de palma":(["music-entertainment","biography"],["business-money"]),
        "electric boogaloo the wild untold story of cannon films":(["music-entertainment"],["business-money"]),
        "coldplay a head full of dreams":(["music-entertainment"],["cults-scams-crime"]),
        "interstellar nolan s odyssey":(["music-entertainment"],["space-universe","science-engineering","adventure-survival","disasters"]),
        "james cameron s story of science fiction":(["music-entertainment"],["science-engineering"]),
        "into the universe with stephen hawking":(["space-universe","science-engineering"],["food-travel"]),
        "unknown cosmic time machine":(["space-universe","science-engineering"],["food-travel"]),
        "challenger the final flight":(["space-universe","science-engineering","disasters"],["food-travel"]),
        "american animals":(["cults-scams-crime"],["food-travel"]),
        "the true story of pirates":(["modern-history-war"],["ancient-history"]),
        "monkey kingdom":(["nature-wildlife"],["ancient-history","adventure-survival","disasters"]),
        "nostalgia for the light":(["space-universe","society-culture"],["ancient-history"]),
        "march of the penguins":(["nature-wildlife"],["adventure-survival","disasters"]),
        "savage kingdom":(["nature-wildlife"],["adventure-survival","disasters"]),
        "the secret world of nature spain":(["nature-wildlife"],["adventure-survival","disasters"]),
        "parenthood":(["nature-wildlife"],["adventure-survival","disasters"]),
        "polar bear":(["nature-wildlife"],["adventure-survival","disasters"]),
        "waking sleeping beauty":(["music-entertainment"],["adventure-survival","disasters"]),
        "the farthest":(["space-universe","science-engineering"],["adventure-survival","disasters"]),
        "good night oppy":(["space-universe","science-engineering"],["adventure-survival","disasters"]),
        "for all mankind":(["space-universe","modern-history-war"],["adventure-survival","disasters"]),
        "the mind explained":(["mind-human-behavior","science-engineering"],[]),
        "mind field":(["mind-human-behavior","science-engineering"],[]),
        "how to change your mind":(["mind-human-behavior"],[]),
        "stutz":(["mind-human-behavior"],[]),
        "three identical strangers":(["mind-human-behavior","cults-scams-crime"],[]),
        "once upon a time life":(["mind-human-behavior"],[]),
        "the human body":(["mind-human-behavior","science-engineering"],[]),
        "the brain with david eagleman":(["mind-human-behavior","science-engineering"],[]),
        "the mind of a murderer":(["mind-human-behavior","cults-scams-crime"],[]),
        "crazy not insane":(["mind-human-behavior","serial-killers"],[]),
        "the iceman and the psychiatrist":(["mind-human-behavior","serial-killers"],[]),
        "forensic files":(["cults-scams-crime"],["science-engineering"]),
        "one last adventure the making of stranger things 5":(["music-entertainment"],["society-culture"]),
    })
    add,remove=corrections.get(title.strip(),([],[]))
    for key in remove:scores.pop(key,None)
    for key in add:scores[key]={"fit":15,"evidence":["editorial review"]}
    for key in EDITORIAL_FIT.get(x["id"],[]):
        scores[key]={"fit":max(15,scores.get(key,{}).get("fit",0)),"evidence":["editorial review"]}
    for old,new in MERGE.items():
        if old in scores:
            former=scores.pop(old)
            if new in scores:
                current=scores[new]
                scores[new]={"fit":max(current["fit"],former["fit"]),"evidence":sorted(set(current["evidence"]+former["evidence"]))}
            else:scores[new]=former
    return apply_subject_review(x,scores)

def score(x,key=None):
    # Established source score; subject evidence only a limited adjustment.
    if not key:return x["score"]
    # Do not alter the accepted cold-cases ranking formula.
    if key=="cold-cases":return x["score"]+min(.36,x["subjects"][key]["fit"]*.025)
    base=x["score"]+min(.7,x["subjects"][key]["fit"]*.045)+EDITORIAL_BOOST.get(key,{}).get(x["id"],0)
    # Audience popularity measures attention, not documentary excellence.
    n=x.get("vote_count",0);v=x.get("vote_average",0)
    if key=="serial-killers" and n>=20:
        base-=max(0,7.4-v)*.85
    if key=="biography" and pop_culture(x) and not crime_led(x):
        base-=.85
    if key=="mind-human-behavior":
        title=normalize(x["title"])
        direct=("the mind explained","mind field","how to change your mind","stutz","three identical strangers","once upon a time life","the human body","the brain with david eagleman","the mind of a murderer","crazy not insane","the iceman and the psychiatrist")
        if title.strip() in direct:base+=.9
        elif pop_culture(x) and not crime_led(x):base-=1.05
    if key in {"business-money","ancient-history","science-engineering","space-universe","food-travel","disasters"} and pop_culture(x) and not crime_led(x):
        base-=1.0
    return base

def visible(x,key):
    # Preserve all candidates in the master; visible rows require evidence of
    # both documentary subject fit and audience quality. Low vote count is
    # uncertainty, not proof of poor quality.
    f=x["subjects"][key]["fit"]
    n=x.get("vote_count",0);v=x.get("vote_average",0);p=x.get("popularity",0)
    if not x.get("poster") or not x.get("overview") or f<4:return False
    if key in EDITORIAL_FIT.get(x["id"],[]):return True
    if n>=10:return v>=6.0
    if n>=3:return v>=6.5 and (f>=5 or n>=5)
    if n>=1:return v>=7 and f>=5 and (p>=.6 or f>=8)
    return f>=8 and p>=1.2

def pop_culture(x):
    tags=[normalize(k) for k in x.get("keywords",[])]
    title=normalize(x["title"])
    strong=("concert film","live concert","concert","music video","boy band","girl group","k pop","pop star","rock band","music tour","world tour","behind the scenes","making of","making a movie","film production","reunion special","celebrity interview","celebrity culture","fan culture","fandom","music documentary","musician","pop singer")
    title_markers=("world tour","live in concert","live at","the reunion","making season","behind the scenes","permission to dance","bring the soul","burn the stage","break the silence","bts","blackpink","stray kids","one direction")
    music="music-entertainment" in x["subjects"]
    return music or any(matches(t,k) for t in strong for k in tags) or any(matches(t,title) for t in title_markers)

def crime_led(x):
    if not any(k in x["subjects"] and visible(x,k) for k in ("serial-killers","cold-cases","cults-scams-crime")):return False
    tags=[normalize(k) for k in x.get("keywords",[])]
    title=normalize(x["title"]); overview=normalize(x.get("overview",""))
    terms=("true crime","murder","homicide","criminal investigation","sexual abuse","sexual assault","fraud","criminal trial","criminal case","human trafficking","serial killer","wrongful conviction","organized crime","crime documentary","criminal justice","rape","criminal charges","criminal prosecution","kidnapping")
    return any(matches(t,title) or any(matches(t,k) for k in tags) for t in terms) or sum(matches(t,overview) for t in terms)>=2

def movie_rank(x):
    substantive=any(k in PRIMARY and visible(x,k) for k in x["subjects"])
    topic=any(k in {"society-culture","business-money"} and visible(x,k) for k in x["subjects"])
    # Celebrity is incidental when the actual subject is a substantive crime investigation.
    if crime_led(x):tier=4
    elif pop_culture(x):tier=0 if not substantive else 1
    elif substantive:tier=4
    elif topic:tier=3
    elif "biography" in x["subjects"] or "sports" in x["subjects"]:tier=1
    else:tier=2
    return (tier,x["score"])

def main():
    p=argparse.ArgumentParser();p.add_argument("--source",required=True);p.add_argument("--out",default="refined");a=p.parse_args()
    with gzip.open(a.source,"rt",encoding="utf-8") as f:raw=json.load(f)
    data=[]
    for x in raw:
        kw={k.lower() for k in x.get("keywords",[])}
        if x["id"] in EXCLUDE or (x["id"] not in SCRIPTED_TRUE_STORY_CROSSOVERS and kw.intersection({"stand-up comedy","clip show","softcore","pornography","docudrama","fictional documentary","mockumentary"})):continue
        x["subjects"]=refine(x);data.append(x)
    rows={k:sorted([x for x in data if k in x["subjects"] and visible(x,k)],key=lambda x:(-score(x,k),x["id"])) for k,_,_ in ROWS}
    # Explicitly requested exceptional crossover gets a prominent, not necessarily first, position.
    for key,cap in (("serial-killers",12),("cults-scams-crime",10)):
        row=rows[key]
        i=next((i for i,x in enumerate(row) if x["id"]=="tt4301160"),None)
        assert i is not None,"Black Bird missing from "+key
        if i>=cap:row.insert(cap-1,row.pop(i))
        print("Black Bird",key,"rank",next(i+1 for i,x in enumerate(row) if x["id"]=="tt4301160"))
    ranked=sorted(data,key=lambda x:(-score(x),x["id"]))
    def preferred(x):return any(k in PRIMARY and visible(x,k) for k in x["subjects"])
    visible_ids={x["id"] for row in rows.values() for x in row}
    eligible={x["id"]:x for row in rows.values() for x in row[:max(1,math.ceil(len(row)*.2))]}
    def choose(pool,n,fraction,seed,protect):
        r=random.Random(seed)
        p=[x for x in pool if preferred(x)];s=[x for x in pool if not preferred(x) and x["id"] in visible_ids]
        p=sorted(p,key=lambda x:(-score(x),x["id"]));s=sorted(s,key=lambda x:(-score(x),x["id"]))
        def rotate(arr,size):
            head=arr[:min(protect,size)]
            tail=arr[len(head):]
            # Favor stronger entries with bounded candidate pool.
            return head+r.sample(tail[:max(0,(size-len(head))*3)],min(size-len(head),len(tail)))
        result=rotate(p,round(n*fraction))+rotate(s,n-round(n*fraction))
        ids={x["id"] for x in result}
        result.extend(x for x in sorted(p+s,key=lambda x:-score(x)) if x["id"] not in ids and len(result)<n)
        if protect>=40:
            # Protect the best 40 within the first 60, not fixed positions.
            protected=sorted([x for x in result if preferred(x)],key=lambda x:(-score(x),x["id"]))[:protect]
            ids={x["id"] for x in protected}
            tail=[x for x in result if x["id"] not in ids]
            strong=sorted([x for x in tail if preferred(x)],key=lambda x:(-score(x),x["id"]))[:60]
            rotating=r.sample(strong,min(20,len(strong)))
            top=protected+rotating;r.shuffle(top)
            top_ids={x["id"] for x in top}
            tail=[x for x in tail if x["id"] not in top_ids];r.shuffle(tail)
            assert ids<={x["id"] for x in top}
            return top+tail
        r.shuffle(result)
        return result
    today=dt.date.today()
    def recent_score(x):
        def parse(v):
            try:return dt.date.fromisoformat(v or "")
            except ValueError:return None
        dates=[parse(x.get("date"))]
        if x["type"]=="series":
            dates.append(parse(x.get("last_air_date")))
        past=[(today-v).days for v in dates if v and v<=today]
        age=min(past,default=9999)
        if age>84 or not x.get("poster") or not x.get("overview"):return None
        if x.get("vote_count",0)>=5 and x.get("vote_average",0)<6:return None
        if x.get("vote_count",0)<3 and x.get("popularity",0)<.8:return None
        # Distinguish a new release/returning series from an upcoming title.
        freshness=4 if age<=14 else 2.7 if age<=28 else 1.2 if age<=56 else .15
        # English-first, with non-English originals allowed when they have strong evidence.
        if x.get("language") not in ("en",None):freshness-=.65
        return freshness+score(x)*.6+min(2,math.log10(x.get("popularity",0)+1))*.55+(.35 if preferred(x) else 0)
    recent=[(recent_score(x),x) for x in ranked]
    trending=[x for _,x in sorted([(v,x) for v,x in recent if v is not None],key=lambda a:(-a[0],a[1]["id"]))[:70]]
    shuffle=choose([x for x in eligible.values() if x.get("vote_count",0)>=5 and x.get("vote_average",0)>=6.5],200,.75,str(today),25)
    # A diverse protected tier: no fixed positions; avoid nature/space crowding.
    must_pool=[x for x in ranked if x["id"] in visible_ids and normalize(x["title"]).strip() not in QC_MUST_DENY and x.get("vote_count",0)>=30 and x.get("vote_average",0)>=7 and (not pop_culture(x) or crime_led(x) or preferred(x))]
    rng=random.Random("documentary-must-balanced-v2:"+str(today.isocalendar()[:2]))
    byid={x["id"]:x for x in must_pool}
    primary_pool=[x for x in must_pool if preferred(x)]
    secondary_pool=[x for x in must_pool if not preferred(x)]
    primary_subjects=[k for k,_,_ in ROWS if k in PRIMARY]
    def group(x):
        matches=[k for k in primary_subjects if k in x["subjects"] and visible(x,k)]
        return max(matches,key=lambda k:(x["subjects"][k]["fit"],-primary_subjects.index(k))) if matches else None
    buckets={k:[x for x in primary_pool if group(x)==k] for k in primary_subjects}
    protected=[x for x in primary_pool if x["id"] in QC_MUST_ANCHORS]
    selected={x["id"] for x in protected}
    while len(protected)<40:
        changed=False
        for k in primary_subjects:
            pick=next((x for x in buckets[k] if x["id"] not in selected),None)
            if pick and len(protected)<40:
                protected.append(pick);selected.add(pick["id"]);changed=True
        if not changed:break
    assert len(protected)==40
    rotating=[]
    candidates={k:[x for x in buckets[k][:60] if x["id"] not in selected] for k in primary_subjects}
    for v in candidates.values():rng.shuffle(v)
    while len(rotating)<20:
        changed=False
        order=list(primary_subjects);rng.shuffle(order)
        for k in order:
            if candidates[k] and len(rotating)<20:
                x=candidates[k].pop();rotating.append(x);selected.add(x["id"]);changed=True
        if not changed:break
    assert len(rotating)==20
    top=protected+rotating;rng.shuffle(top)
    remaining=[x for x in primary_pool if x["id"] not in selected]
    # 170 substantive entries, 30 other strong documentary subjects.
    tail=rng.sample(remaining[:min(len(remaining),330)],110)
    secondary=secondary_pool[:90]
    # Protect standout sports and business films among the secondary selections.
    secondary_picks=[x for x in secondary if x["id"] in {"tt8420184","tt1016268","tt12588416"}]
    other=[x for x in secondary if x not in secondary_picks]
    secondary_picks+=rng.sample(other,30-len(secondary_picks))
    tail+=secondary_picks;rng.shuffle(tail)
    must=top+tail
    assert len(must)==200 and {x["id"] for x in protected}<={x["id"] for x in must[:60]}
    movie_pool=[x for x in ranked if x["type"]=="movie" and x.get("poster") and x.get("vote_count",0)>=20 and x.get("vote_average",0)>=6.5]
    movies=sorted(movie_pool,key=lambda x:(-movie_rank(x)[0],-movie_rank(x)[1],x["id"]))[:300]
    assert not any(pop_culture(x) and not crime_led(x) and not any(k in PRIMARY and visible(x,k) for k in x["subjects"]) for x in movies[:100])
    for key in ("serial-killers","cults-scams-crime"):
        assert any(x["id"]=="tt10081386" for x in rows[key]), "Requested title missing from "+key
    print("Documentary Movies first 25:", " | ".join(x["title"] for x in movies[:25]))
    print("Very Scary People ranks:", {key:next(i+1 for i,x in enumerate(rows[key]) if x["id"]=="tt10081386") for key in ("serial-killers","cults-scams-crime")})
    print("Movie row entertainment-only count:",sum(pop_culture(x) and not crime_led(x) for x in movies))
    print("Movie row crime-led celebrity exceptions:",[x["title"] for x in movies if pop_culture(x) and crime_led(x)])
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    with gzip.open(out/"documentary-master-preview.json.gz","wt",encoding="utf-8") as f:json.dump(data,f,ensure_ascii=False)
    preview={k:[{"title":x["title"],"id":x["id"],"score":x["score"],"subjects":x["subjects"]} for x in row[:50]] for k,row in rows.items()}
    for k,row in (("new-trending",trending),("must-watch",must),("daily-shuffle",shuffle),("documentary-movies",movies)):preview[k]=[{"title":x["title"],"id":x["id"],"score":x["score"],"subjects":x["subjects"]} for x in row]
    ordered=[("new-trending",trending),("daily-shuffle",shuffle),("must-watch",must),("documentary-movies",movies),*rows.items()]
    (out/"catalogs.json").write_text(json.dumps({key:[x["id"] for x in row] for key,row in ordered},ensure_ascii=False))
    (out/"review.json").write_text(json.dumps(preview,indent=2,ensure_ascii=False))
    assert all(len({x["id"] for x in row})==len(row) for row in [*rows.values(),must,shuffle,movies,trending])
    audit={"master":len(data),"unique_subject_visible":len(visible_ids),"new_trending":len(trending),"unclassified":sum(not x["subjects"] for x in data),"counts":{k:len(v) for k,v in rows.items()},"must_watch":{"count":len(must),"primary":sum(map(preferred,must)),"protected_window":60,"fixed_positions":0},"daily_shuffle":{"count":len(shuffle),"primary":sum(map(preferred,shuffle))}}
    (out/"audit.json").write_text(json.dumps(audit,indent=2))
    print(json.dumps(audit,indent=2))
    print("Subject visibility audit:",json.dumps({k:{"visible":len(row),"candidate":sum(k in x["subjects"] for x in data),"under_3_votes":sum(x.get("vote_count",0)<3 for x in row)} for k,row in rows.items()}))
    print("new-trending:", " | ".join(x["title"] for x in trending[:15]))
    for k,row in rows.items():print(k,":"," | ".join(x["title"] for x in row[:15]))
    print("Must Watch protected subject balance:",json.dumps({k:sum(group(x)==k for x in protected) for k in primary_subjects}))
    print("Must Watch rotating first 15:", " | ".join(x["title"] for x in must[:15]))
if __name__=="__main__":main()
