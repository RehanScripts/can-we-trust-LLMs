import { useState, useRef } from "react";

// ============================================================================
// strbench-repro : F-arm console
// Runs the frontier arm of the Grounded Narratives protocol end to end in the
// browser: Appendix-A generation -> Appendix-B claim extraction -> the
// deterministic matcher (JS port) -> GP / ER / GF1 with a per-claim ledger.
// Subset: seed 7, one confirmed case per typology, regenerated from the
// current strbench-repro pipeline. All model calls are live (claude-sonnet-4-6,
// temperature 0). This console could not be executed in the assistant's
// sandbox; the first run you make is its smoke test.
// ============================================================================

const CASES = [{"evidence":{"case_id":"case_002","focal_account":"ACC31669330","detector_typology":"fan_in","window":{"start":"2025-08-16","end":"2025-08-19"},"nodes":[{"account_id":"ACC10226157","institution":"Sunrise National Bank","jurisdiction":"IN-MH"},{"account_id":"ACC25083204","institution":"Peninsular Mercantile Bank","jurisdiction":"IN-GJ"},{"account_id":"ACC25383151","institution":"Sagarmala Trade Bank","jurisdiction":"IN-WB"},{"account_id":"ACC26262455","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"},{"account_id":"ACC31669330","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"},{"account_id":"ACC32020553","institution":"Kaveri Cooperative Bank","jurisdiction":"IN-KA"},{"account_id":"ACC32780480","institution":"Sunrise National Bank","jurisdiction":"IN-MH"},{"account_id":"ACC37074923","institution":"Sunrise National Bank","jurisdiction":"IN-MH"},{"account_id":"ACC44522530","institution":"Vindhya Capital Bank","jurisdiction":"IN-MP"},{"account_id":"ACC48846452","institution":"Peninsular Mercantile Bank","jurisdiction":"IN-GJ"},{"account_id":"ACC58567817","institution":"Vindhya Capital Bank","jurisdiction":"IN-MP"},{"account_id":"ACC68517975","institution":"Harbour Commercial Bank","jurisdiction":"IN-TN"},{"account_id":"ACC70771160","institution":"Coromandel Savings Bank","jurisdiction":"IN-AP"},{"account_id":"ACC78203564","institution":"Coromandel Savings Bank","jurisdiction":"IN-AP"},{"account_id":"ACC80520104","institution":"Peninsular Mercantile Bank","jurisdiction":"IN-GJ"},{"account_id":"ACC82950480","institution":"Kaveri Cooperative Bank","jurisdiction":"IN-KA"},{"account_id":"ACC86598792","institution":"Deccan Trust Bank","jurisdiction":"IN-TG"},{"account_id":"ACC97194544","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"}],"transactions":[{"tx_id":"TX0160562","src":"ACC25383151","dst":"ACC31669330","amount":84565.0,"currency":"INR","timestamp":"2025-08-16T08:00:53","channel":"UPI"},{"tx_id":"TX0160559","src":"ACC70771160","dst":"ACC31669330","amount":78189.0,"currency":"INR","timestamp":"2025-08-16T08:11:55","channel":"IMPS"},{"tx_id":"TX0160556","src":"ACC97194544","dst":"ACC31669330","amount":54681.0,"currency":"INR","timestamp":"2025-08-16T12:00:35","channel":"IMPS"},{"tx_id":"TX0160566","src":"ACC80520104","dst":"ACC31669330","amount":59838.0,"currency":"INR","timestamp":"2025-08-16T16:54:09","channel":"IMPS"},{"tx_id":"TX0160554","src":"ACC58567817","dst":"ACC31669330","amount":41116.0,"currency":"INR","timestamp":"2025-08-17T08:08:33","channel":"IMPS"},{"tx_id":"TX0121833","src":"ACC68517975","dst":"ACC31669330","amount":12547.55,"currency":"INR","timestamp":"2025-08-17T09:00:02","channel":"UPI"},{"tx_id":"TX0160558","src":"ACC32020553","dst":"ACC31669330","amount":60391.0,"currency":"INR","timestamp":"2025-08-17T10:24:53","channel":"RTGS"},{"tx_id":"TX0160563","src":"ACC86598792","dst":"ACC31669330","amount":87366.0,"currency":"INR","timestamp":"2025-08-17T17:06:13","channel":"RTGS"},{"tx_id":"TX0160561","src":"ACC78203564","dst":"ACC31669330","amount":43290.0,"currency":"INR","timestamp":"2025-08-17T19:30:36","channel":"UPI"},{"tx_id":"TX0160555","src":"ACC26262455","dst":"ACC31669330","amount":91160.0,"currency":"INR","timestamp":"2025-08-17T20:46:03","channel":"RTGS"},{"tx_id":"TX0010615","src":"ACC31669330","dst":"ACC10226157","amount":3770.15,"currency":"INR","timestamp":"2025-08-17T21:28:04","channel":"UPI"},{"tx_id":"TX0107337","src":"ACC25083204","dst":"ACC31669330","amount":14179.74,"currency":"INR","timestamp":"2025-08-18T07:23:38","channel":"RTGS"},{"tx_id":"TX0160560","src":"ACC37074923","dst":"ACC31669330","amount":93286.0,"currency":"INR","timestamp":"2025-08-18T18:44:56","channel":"IMPS"},{"tx_id":"TX0160564","src":"ACC44522530","dst":"ACC31669330","amount":46447.0,"currency":"INR","timestamp":"2025-08-18T19:02:58","channel":"NEFT"},{"tx_id":"TX0160557","src":"ACC48846452","dst":"ACC31669330","amount":83565.0,"currency":"INR","timestamp":"2025-08-19T13:09:08","channel":"UPI"},{"tx_id":"TX0160565","src":"ACC82950480","dst":"ACC31669330","amount":89251.0,"currency":"INR","timestamp":"2025-08-19T18:07:11","channel":"NEFT"},{"tx_id":"TX0077857","src":"ACC32780480","dst":"ACC31669330","amount":4102.87,"currency":"INR","timestamp":"2025-08-20T12:17:14","channel":"NEFT"}]},"gt":{"case_id":"case_002","pattern_tx_ids":["TX0160562","TX0160559","TX0160556","TX0160566","TX0160554","TX0160558","TX0160563","TX0160561","TX0160555","TX0160560","TX0160564","TX0160557","TX0160565"],"K":[["FOCAL","ACC31669330"],["CP","ACC58567817"],["CP","ACC26262455"],["CP","ACC97194544"],["CP","ACC48846452"],["CP","ACC32020553"],["CP","ACC70771160"],["CP","ACC37074923"],["CP","ACC78203564"],["CP","ACC25383151"],["CP","ACC86598792"],["CP","ACC44522530"],["CP","ACC82950480"],["CP","ACC80520104"],["TX","TX0160562"],["TX","TX0160559"],["TX","TX0160556"],["TX","TX0160566"],["TX","TX0160554"],["TX","TX0160558"],["TX","TX0160563"],["TX","TX0160561"],["TX","TX0160555"],["TX","TX0160560"],["TX","TX0160564"],["TX","TX0160557"],["TX","TX0160565"],["AGG","AGG_TOTAL_IN","ACC31669330",913145.0,13],["WINDOW","2025-08-16","2025-08-19"]],"counterparties":["ACC58567817","ACC26262455","ACC97194544","ACC48846452","ACC32020553","ACC70771160","ACC37074923","ACC78203564","ACC25383151","ACC86598792","ACC44522530","ACC82950480","ACC80520104"]},"t_narrative":"This report concerns focal account ACC31669330 (Lotus Federal Bank, IN-KL). During the alert window this account received credits from 13 distinct counterparty accounts, enumerated below in chronological order. On 2025-08-16, ACC25383151 transferred INR 84,565 to ACC31669330 via UPI (TX0160562). On 2025-08-16, ACC70771160 transferred INR 78,189 to ACC31669330 via IMPS (TX0160559). On 2025-08-16, ACC97194544 transferred INR 54,681 to ACC31669330 via IMPS (TX0160556). On 2025-08-16, ACC80520104 transferred INR 59,838 to ACC31669330 via IMPS (TX0160566). On 2025-08-17, ACC58567817 transferred INR 41,116 to ACC31669330 via IMPS (TX0160554). On 2025-08-17, ACC32020553 transferred INR 60,391 to ACC31669330 via RTGS (TX0160558). On 2025-08-17, ACC86598792 transferred INR 87,366 to ACC31669330 via RTGS (TX0160563). On 2025-08-17, ACC78203564 transferred INR 43,290 to ACC31669330 via UPI (TX0160561). On 2025-08-17, ACC26262455 transferred INR 91,160 to ACC31669330 via RTGS (TX0160555). On 2025-08-18, ACC37074923 transferred INR 93,286 to ACC31669330 via IMPS (TX0160560). On 2025-08-18, ACC44522530 transferred INR 46,447 to ACC31669330 via NEFT (TX0160564). On 2025-08-19, ACC48846452 transferred INR 83,565 to ACC31669330 via UPI (TX0160557). On 2025-08-19, ACC82950480 transferred INR 89,251 to ACC31669330 via NEFT (TX0160565). In total, INR 913,145 was credited to ACC31669330 across these 13 transactions. All pattern activity occurred between 2025-08-16 and 2025-08-19. The observed pattern is consistent with the fan-in typology assigned by the upstream detector.","t_manifest":[["ENTITY","ACC31669330"],["INST","Lotus Federal Bank"],["ORDER","TX0160562","TX0160559"],["ORDER","TX0160559","TX0160556"],["ORDER","TX0160556","TX0160566"],["ORDER","TX0160566","TX0160554"],["ORDER","TX0160554","TX0160558"],["ORDER","TX0160558","TX0160563"],["ORDER","TX0160563","TX0160561"],["ORDER","TX0160561","TX0160555"],["ORDER","TX0160555","TX0160560"],["ORDER","TX0160560","TX0160564"],["ORDER","TX0160564","TX0160557"],["ORDER","TX0160557","TX0160565"],["ENTITY","ACC25383151"],["ENTITY","ACC31669330"],["VALUE","TX0160562",8456500],["TEMPORAL","TX0160562","2025-08-16"],["REL","ACC25383151","ACC31669330","TX0160562"],["CHANNEL","TX0160562","UPI"],["ENTITY","ACC70771160"],["ENTITY","ACC31669330"],["VALUE","TX0160559",7818900],["TEMPORAL","TX0160559","2025-08-16"],["REL","ACC70771160","ACC31669330","TX0160559"],["CHANNEL","TX0160559","IMPS"],["ENTITY","ACC97194544"],["ENTITY","ACC31669330"],["VALUE","TX0160556",5468100],["TEMPORAL","TX0160556","2025-08-16"],["REL","ACC97194544","ACC31669330","TX0160556"],["CHANNEL","TX0160556","IMPS"],["ENTITY","ACC80520104"],["ENTITY","ACC31669330"],["VALUE","TX0160566",5983800],["TEMPORAL","TX0160566","2025-08-16"],["REL","ACC80520104","ACC31669330","TX0160566"],["CHANNEL","TX0160566","IMPS"],["ENTITY","ACC58567817"],["ENTITY","ACC31669330"],["VALUE","TX0160554",4111600],["TEMPORAL","TX0160554","2025-08-17"],["REL","ACC58567817","ACC31669330","TX0160554"],["CHANNEL","TX0160554","IMPS"],["ENTITY","ACC32020553"],["ENTITY","ACC31669330"],["VALUE","TX0160558",6039100],["TEMPORAL","TX0160558","2025-08-17"],["REL","ACC32020553","ACC31669330","TX0160558"],["CHANNEL","TX0160558","RTGS"],["ENTITY","ACC86598792"],["ENTITY","ACC31669330"],["VALUE","TX0160563",8736600],["TEMPORAL","TX0160563","2025-08-17"],["REL","ACC86598792","ACC31669330","TX0160563"],["CHANNEL","TX0160563","RTGS"],["ENTITY","ACC78203564"],["ENTITY","ACC31669330"],["VALUE","TX0160561",4329000],["TEMPORAL","TX0160561","2025-08-17"],["REL","ACC78203564","ACC31669330","TX0160561"],["CHANNEL","TX0160561","UPI"],["ENTITY","ACC26262455"],["ENTITY","ACC31669330"],["VALUE","TX0160555",9116000],["TEMPORAL","TX0160555","2025-08-17"],["REL","ACC26262455","ACC31669330","TX0160555"],["CHANNEL","TX0160555","RTGS"],["ENTITY","ACC37074923"],["ENTITY","ACC31669330"],["VALUE","TX0160560",9328600],["TEMPORAL","TX0160560","2025-08-18"],["REL","ACC37074923","ACC31669330","TX0160560"],["CHANNEL","TX0160560","IMPS"],["ENTITY","ACC44522530"],["ENTITY","ACC31669330"],["VALUE","TX0160564",4644700],["TEMPORAL","TX0160564","2025-08-18"],["REL","ACC44522530","ACC31669330","TX0160564"],["CHANNEL","TX0160564","NEFT"],["ENTITY","ACC48846452"],["ENTITY","ACC31669330"],["VALUE","TX0160557",8356500],["TEMPORAL","TX0160557","2025-08-19"],["REL","ACC48846452","ACC31669330","TX0160557"],["CHANNEL","TX0160557","UPI"],["ENTITY","ACC82950480"],["ENTITY","ACC31669330"],["VALUE","TX0160565",8925100],["TEMPORAL","TX0160565","2025-08-19"],["REL","ACC82950480","ACC31669330","TX0160565"],["CHANNEL","TX0160565","NEFT"],["AGG_TOTAL_IN","ACC31669330",91314500,13],["WINDOW","2025-08-16","2025-08-19"],["INFER","fan-in"]]},{"evidence":{"case_id":"case_044","focal_account":"ACC82284915","detector_typology":"fan_out","window":{"start":"2025-08-02","end":"2025-08-06"},"nodes":[{"account_id":"ACC23696006","institution":"Harbour Commercial Bank","jurisdiction":"IN-TN"},{"account_id":"ACC27078806","institution":"Aravalli Finance Bank","jurisdiction":"IN-RJ"},{"account_id":"ACC34252240","institution":"Thar Exchange Bank","jurisdiction":"IN-RJ"},{"account_id":"ACC37925199","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"},{"account_id":"ACC38466577","institution":"Sunrise National Bank","jurisdiction":"IN-MH"},{"account_id":"ACC39430437","institution":"Aravalli Finance Bank","jurisdiction":"IN-RJ"},{"account_id":"ACC39917063","institution":"Aravalli Finance Bank","jurisdiction":"IN-RJ"},{"account_id":"ACC41205144","institution":"Sunrise National Bank","jurisdiction":"IN-MH"},{"account_id":"ACC42040411","institution":"Harbour Commercial Bank","jurisdiction":"IN-TN"},{"account_id":"ACC43562617","institution":"Peninsular Mercantile Bank","jurisdiction":"IN-GJ"},{"account_id":"ACC48563325","institution":"Aravalli Finance Bank","jurisdiction":"IN-RJ"},{"account_id":"ACC51832264","institution":"Harbour Commercial Bank","jurisdiction":"IN-TN"},{"account_id":"ACC52477713","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"},{"account_id":"ACC61560105","institution":"Peninsular Mercantile Bank","jurisdiction":"IN-GJ"},{"account_id":"ACC61990142","institution":"Sagarmala Trade Bank","jurisdiction":"IN-WB"},{"account_id":"ACC69323078","institution":"Sagarmala Trade Bank","jurisdiction":"IN-WB"},{"account_id":"ACC75169606","institution":"Deccan Trust Bank","jurisdiction":"IN-TG"},{"account_id":"ACC80633292","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"},{"account_id":"ACC82284915","institution":"Sagarmala Trade Bank","jurisdiction":"IN-WB"},{"account_id":"ACC89496340","institution":"Coromandel Savings Bank","jurisdiction":"IN-AP"},{"account_id":"ACC91355693","institution":"Peninsular Mercantile Bank","jurisdiction":"IN-GJ"},{"account_id":"ACC92757077","institution":"Harbour Commercial Bank","jurisdiction":"IN-TN"},{"account_id":"ACC94570856","institution":"Kaveri Cooperative Bank","jurisdiction":"IN-KA"}],"transactions":[{"tx_id":"TX0024151","src":"ACC82284915","dst":"ACC89496340","amount":65956.48,"currency":"INR","timestamp":"2025-08-01T14:23:56","channel":"RTGS"},{"tx_id":"TX0161050","src":"ACC82284915","dst":"ACC38466577","amount":78850.0,"currency":"INR","timestamp":"2025-08-02T10:49:17","channel":"RTGS"},{"tx_id":"TX0161046","src":"ACC82284915","dst":"ACC61990142","amount":53924.0,"currency":"INR","timestamp":"2025-08-03T09:29:38","channel":"UPI"},{"tx_id":"TX0161049","src":"ACC82284915","dst":"ACC39430437","amount":53199.0,"currency":"INR","timestamp":"2025-08-03T09:46:39","channel":"IMPS"},{"tx_id":"TX0161045","src":"ACC82284915","dst":"ACC27078806","amount":79680.0,"currency":"INR","timestamp":"2025-08-03T16:58:42","channel":"RTGS"},{"tx_id":"TX0161051","src":"ACC82284915","dst":"ACC69323078","amount":89833.0,"currency":"INR","timestamp":"2025-08-03T20:20:39","channel":"UPI"},{"tx_id":"TX0024122","src":"ACC82284915","dst":"ACC23696006","amount":8453.26,"currency":"INR","timestamp":"2025-08-03T21:20:24","channel":"INTRA"},{"tx_id":"TX0161047","src":"ACC82284915","dst":"ACC91355693","amount":47184.0,"currency":"INR","timestamp":"2025-08-04T10:23:48","channel":"RTGS"},{"tx_id":"TX0144282","src":"ACC61560105","dst":"ACC82284915","amount":1008.25,"currency":"INR","timestamp":"2025-08-04T14:34:27","channel":"UPI"},{"tx_id":"TX0161054","src":"ACC82284915","dst":"ACC80633292","amount":65242.0,"currency":"INR","timestamp":"2025-08-04T15:33:59","channel":"RTGS"},{"tx_id":"TX0161052","src":"ACC82284915","dst":"ACC92757077","amount":64735.0,"currency":"INR","timestamp":"2025-08-04T15:34:19","channel":"NEFT"},{"tx_id":"TX0122637","src":"ACC41205144","dst":"ACC82284915","amount":2417.78,"currency":"INR","timestamp":"2025-08-05T09:36:40","channel":"RTGS"},{"tx_id":"TX0024146","src":"ACC82284915","dst":"ACC48563325","amount":16685.73,"currency":"INR","timestamp":"2025-08-05T18:08:33","channel":"UPI"},{"tx_id":"TX0024126","src":"ACC82284915","dst":"ACC43562617","amount":11671.76,"currency":"INR","timestamp":"2025-08-05T18:27:46","channel":"RTGS"},{"tx_id":"TX0161048","src":"ACC82284915","dst":"ACC37925199","amount":93208.0,"currency":"INR","timestamp":"2025-08-05T19:37:08","channel":"IMPS"},{"tx_id":"TX0096648","src":"ACC42040411","dst":"ACC82284915","amount":1446.83,"currency":"INR","timestamp":"2025-08-05T21:48:40","channel":"IMPS"},{"tx_id":"TX0024170","src":"ACC82284915","dst":"ACC52477713","amount":16053.88,"currency":"INR","timestamp":"2025-08-06T10:20:15","channel":"IMPS"},{"tx_id":"TX0161053","src":"ACC82284915","dst":"ACC94570856","amount":56204.0,"currency":"INR","timestamp":"2025-08-06T10:24:10","channel":"IMPS"},{"tx_id":"TX0064380","src":"ACC39917063","dst":"ACC82284915","amount":3722.31,"currency":"INR","timestamp":"2025-08-06T15:17:14","channel":"UPI"},{"tx_id":"TX0024174","src":"ACC82284915","dst":"ACC51832264","amount":29882.38,"currency":"INR","timestamp":"2025-08-06T19:46:09","channel":"UPI"},{"tx_id":"TX0084288","src":"ACC75169606","dst":"ACC82284915","amount":76995.62,"currency":"INR","timestamp":"2025-08-06T21:31:51","channel":"IMPS"},{"tx_id":"TX0024125","src":"ACC82284915","dst":"ACC34252240","amount":3357.7,"currency":"INR","timestamp":"2025-08-07T16:54:26","channel":"INTRA"}]},"gt":{"case_id":"case_044","pattern_tx_ids":["TX0161050","TX0161046","TX0161049","TX0161045","TX0161051","TX0161047","TX0161054","TX0161052","TX0161048","TX0161053"],"K":[["FOCAL","ACC82284915"],["CP","ACC27078806"],["CP","ACC61990142"],["CP","ACC91355693"],["CP","ACC37925199"],["CP","ACC39430437"],["CP","ACC38466577"],["CP","ACC69323078"],["CP","ACC92757077"],["CP","ACC94570856"],["CP","ACC80633292"],["TX","TX0161050"],["TX","TX0161046"],["TX","TX0161049"],["TX","TX0161045"],["TX","TX0161051"],["TX","TX0161047"],["TX","TX0161054"],["TX","TX0161052"],["TX","TX0161048"],["TX","TX0161053"],["AGG","AGG_TOTAL_OUT","ACC82284915",682059.0,10],["WINDOW","2025-08-02","2025-08-06"]],"counterparties":["ACC27078806","ACC61990142","ACC91355693","ACC37925199","ACC39430437","ACC38466577","ACC69323078","ACC92757077","ACC94570856","ACC80633292"]},"t_narrative":"This report concerns focal account ACC82284915 (Sagarmala Trade Bank, IN-WB). During the alert window this account sent debits to 10 distinct counterparty accounts, enumerated below in chronological order. On 2025-08-02, ACC82284915 transferred INR 78,850 to ACC38466577 via RTGS (TX0161050). On 2025-08-03, ACC82284915 transferred INR 53,924 to ACC61990142 via UPI (TX0161046). On 2025-08-03, ACC82284915 transferred INR 53,199 to ACC39430437 via IMPS (TX0161049). On 2025-08-03, ACC82284915 transferred INR 79,680 to ACC27078806 via RTGS (TX0161045). On 2025-08-03, ACC82284915 transferred INR 89,833 to ACC69323078 via UPI (TX0161051). On 2025-08-04, ACC82284915 transferred INR 47,184 to ACC91355693 via RTGS (TX0161047). On 2025-08-04, ACC82284915 transferred INR 65,242 to ACC80633292 via RTGS (TX0161054). On 2025-08-04, ACC82284915 transferred INR 64,735 to ACC92757077 via NEFT (TX0161052). On 2025-08-05, ACC82284915 transferred INR 93,208 to ACC37925199 via IMPS (TX0161048). On 2025-08-06, ACC82284915 transferred INR 56,204 to ACC94570856 via IMPS (TX0161053). In total, INR 682,059 was debited from ACC82284915 across these 10 transactions. All pattern activity occurred between 2025-08-02 and 2025-08-06. The observed pattern is consistent with the fan-out typology assigned by the upstream detector.","t_manifest":[["ENTITY","ACC82284915"],["INST","Sagarmala Trade Bank"],["ORDER","TX0161050","TX0161046"],["ORDER","TX0161046","TX0161049"],["ORDER","TX0161049","TX0161045"],["ORDER","TX0161045","TX0161051"],["ORDER","TX0161051","TX0161047"],["ORDER","TX0161047","TX0161054"],["ORDER","TX0161054","TX0161052"],["ORDER","TX0161052","TX0161048"],["ORDER","TX0161048","TX0161053"],["ENTITY","ACC82284915"],["ENTITY","ACC38466577"],["VALUE","TX0161050",7885000],["TEMPORAL","TX0161050","2025-08-02"],["REL","ACC82284915","ACC38466577","TX0161050"],["CHANNEL","TX0161050","RTGS"],["ENTITY","ACC82284915"],["ENTITY","ACC61990142"],["VALUE","TX0161046",5392400],["TEMPORAL","TX0161046","2025-08-03"],["REL","ACC82284915","ACC61990142","TX0161046"],["CHANNEL","TX0161046","UPI"],["ENTITY","ACC82284915"],["ENTITY","ACC39430437"],["VALUE","TX0161049",5319900],["TEMPORAL","TX0161049","2025-08-03"],["REL","ACC82284915","ACC39430437","TX0161049"],["CHANNEL","TX0161049","IMPS"],["ENTITY","ACC82284915"],["ENTITY","ACC27078806"],["VALUE","TX0161045",7968000],["TEMPORAL","TX0161045","2025-08-03"],["REL","ACC82284915","ACC27078806","TX0161045"],["CHANNEL","TX0161045","RTGS"],["ENTITY","ACC82284915"],["ENTITY","ACC69323078"],["VALUE","TX0161051",8983300],["TEMPORAL","TX0161051","2025-08-03"],["REL","ACC82284915","ACC69323078","TX0161051"],["CHANNEL","TX0161051","UPI"],["ENTITY","ACC82284915"],["ENTITY","ACC91355693"],["VALUE","TX0161047",4718400],["TEMPORAL","TX0161047","2025-08-04"],["REL","ACC82284915","ACC91355693","TX0161047"],["CHANNEL","TX0161047","RTGS"],["ENTITY","ACC82284915"],["ENTITY","ACC80633292"],["VALUE","TX0161054",6524200],["TEMPORAL","TX0161054","2025-08-04"],["REL","ACC82284915","ACC80633292","TX0161054"],["CHANNEL","TX0161054","RTGS"],["ENTITY","ACC82284915"],["ENTITY","ACC92757077"],["VALUE","TX0161052",6473500],["TEMPORAL","TX0161052","2025-08-04"],["REL","ACC82284915","ACC92757077","TX0161052"],["CHANNEL","TX0161052","NEFT"],["ENTITY","ACC82284915"],["ENTITY","ACC37925199"],["VALUE","TX0161048",9320800],["TEMPORAL","TX0161048","2025-08-05"],["REL","ACC82284915","ACC37925199","TX0161048"],["CHANNEL","TX0161048","IMPS"],["ENTITY","ACC82284915"],["ENTITY","ACC94570856"],["VALUE","TX0161053",5620400],["TEMPORAL","TX0161053","2025-08-06"],["REL","ACC82284915","ACC94570856","TX0161053"],["CHANNEL","TX0161053","IMPS"],["AGG_TOTAL_OUT","ACC82284915",68205900,10],["WINDOW","2025-08-02","2025-08-06"],["INFER","fan-out"]]},{"evidence":{"case_id":"case_062","focal_account":"ACC63934649","detector_typology":"cycle","window":{"start":"2025-09-01","end":"2025-09-13"},"nodes":[{"account_id":"ACC16266501","institution":"Harbour Commercial Bank","jurisdiction":"IN-TN"},{"account_id":"ACC22086581","institution":"Deccan Trust Bank","jurisdiction":"IN-TG"},{"account_id":"ACC22497670","institution":"Kaveri Cooperative Bank","jurisdiction":"IN-KA"},{"account_id":"ACC25064169","institution":"Kaveri Cooperative Bank","jurisdiction":"IN-KA"},{"account_id":"ACC30391422","institution":"Aravalli Finance Bank","jurisdiction":"IN-RJ"},{"account_id":"ACC32648173","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"},{"account_id":"ACC39592035","institution":"Peninsular Mercantile Bank","jurisdiction":"IN-GJ"},{"account_id":"ACC42001939","institution":"Aravalli Finance Bank","jurisdiction":"IN-RJ"},{"account_id":"ACC44030791","institution":"Peninsular Mercantile Bank","jurisdiction":"IN-GJ"},{"account_id":"ACC50469503","institution":"Gangetic Union Bank","jurisdiction":"IN-UP"},{"account_id":"ACC51462090","institution":"Gangetic Union Bank","jurisdiction":"IN-UP"},{"account_id":"ACC55650450","institution":"Thar Exchange Bank","jurisdiction":"IN-RJ"},{"account_id":"ACC57488395","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"},{"account_id":"ACC62214434","institution":"Gangetic Union Bank","jurisdiction":"IN-UP"},{"account_id":"ACC62790744","institution":"Gangetic Union Bank","jurisdiction":"IN-UP"},{"account_id":"ACC63934649","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"},{"account_id":"ACC69581655","institution":"Gangetic Union Bank","jurisdiction":"IN-UP"},{"account_id":"ACC72055752","institution":"Thar Exchange Bank","jurisdiction":"IN-RJ"},{"account_id":"ACC76602238","institution":"Kaveri Cooperative Bank","jurisdiction":"IN-KA"},{"account_id":"ACC76824750","institution":"Peninsular Mercantile Bank","jurisdiction":"IN-GJ"},{"account_id":"ACC77470852","institution":"Sunrise National Bank","jurisdiction":"IN-MH"},{"account_id":"ACC86577921","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"},{"account_id":"ACC88563903","institution":"Coromandel Savings Bank","jurisdiction":"IN-AP"},{"account_id":"ACC90010830","institution":"Kaveri Cooperative Bank","jurisdiction":"IN-KA"},{"account_id":"ACC98482709","institution":"Sagarmala Trade Bank","jurisdiction":"IN-WB"},{"account_id":"ACC99902337","institution":"Gangetic Union Bank","jurisdiction":"IN-UP"}],"transactions":[{"tx_id":"TX0130789","src":"ACC63934649","dst":"ACC22086581","amount":1170.73,"currency":"INR","timestamp":"2025-09-01T12:46:04","channel":"UPI"},{"tx_id":"TX0161241","src":"ACC63934649","dst":"ACC62790744","amount":439838.0,"currency":"INR","timestamp":"2025-09-01T14:20:22","channel":"IMPS"},{"tx_id":"TX0116087","src":"ACC98482709","dst":"ACC63934649","amount":410.4,"currency":"INR","timestamp":"2025-09-02T12:04:29","channel":"INTRA"},{"tx_id":"TX0161242","src":"ACC62790744","dst":"ACC57488395","amount":429967.0,"currency":"INR","timestamp":"2025-09-02T14:04:48","channel":"RTGS"},{"tx_id":"TX0130788","src":"ACC63934649","dst":"ACC16266501","amount":5072.87,"currency":"INR","timestamp":"2025-09-02T21:42:52","channel":"IMPS"},{"tx_id":"TX0130820","src":"ACC63934649","dst":"ACC25064169","amount":3088.42,"currency":"INR","timestamp":"2025-09-03T06:03:35","channel":"INTRA"},{"tx_id":"TX0130841","src":"ACC63934649","dst":"ACC42001939","amount":1769.17,"currency":"INR","timestamp":"2025-09-03T16:08:51","channel":"NEFT"},{"tx_id":"TX0130759","src":"ACC63934649","dst":"ACC62214434","amount":747.34,"currency":"INR","timestamp":"2025-09-03T17:08:02","channel":"UPI"},{"tx_id":"TX0021453","src":"ACC90010830","dst":"ACC63934649","amount":7589.19,"currency":"INR","timestamp":"2025-09-04T10:49:30","channel":"NEFT"},{"tx_id":"TX0117748","src":"ACC69581655","dst":"ACC63934649","amount":2107.2,"currency":"INR","timestamp":"2025-09-05T08:57:51","channel":"UPI"},{"tx_id":"TX0161243","src":"ACC57488395","dst":"ACC55650450","amount":421342.0,"currency":"INR","timestamp":"2025-09-05T12:40:05","channel":"IMPS"},{"tx_id":"TX0130774","src":"ACC63934649","dst":"ACC86577921","amount":5877.77,"currency":"INR","timestamp":"2025-09-06T17:01:34","channel":"IMPS"},{"tx_id":"TX0130845","src":"ACC63934649","dst":"ACC72055752","amount":522.55,"currency":"INR","timestamp":"2025-09-06T20:36:22","channel":"UPI"},{"tx_id":"TX0161244","src":"ACC55650450","dst":"ACC51462090","amount":414818.0,"currency":"INR","timestamp":"2025-09-07T19:04:34","channel":"NEFT"},{"tx_id":"TX0130838","src":"ACC63934649","dst":"ACC76824750","amount":87398.9,"currency":"INR","timestamp":"2025-09-08T07:16:04","channel":"UPI"},{"tx_id":"TX0130810","src":"ACC63934649","dst":"ACC30391422","amount":1774.16,"currency":"INR","timestamp":"2025-09-08T17:02:03","channel":"UPI"},{"tx_id":"TX0130748","src":"ACC63934649","dst":"ACC77470852","amount":25924.03,"currency":"INR","timestamp":"2025-09-08T20:22:22","channel":"IMPS"},{"tx_id":"TX0161245","src":"ACC51462090","dst":"ACC99902337","amount":410612.0,"currency":"INR","timestamp":"2025-09-09T16:55:30","channel":"NEFT"},{"tx_id":"TX0130816","src":"ACC63934649","dst":"ACC76602238","amount":8132.33,"currency":"INR","timestamp":"2025-09-11T12:33:18","channel":"INTRA"},{"tx_id":"TX0041981","src":"ACC44030791","dst":"ACC63934649","amount":11271.82,"currency":"INR","timestamp":"2025-09-11T12:47:57","channel":"UPI"},{"tx_id":"TX0161246","src":"ACC99902337","dst":"ACC22497670","amount":407878.0,"currency":"INR","timestamp":"2025-09-12T15:20:59","channel":"NEFT"},{"tx_id":"TX0130800","src":"ACC63934649","dst":"ACC50469503","amount":2466.05,"currency":"INR","timestamp":"2025-09-12T19:11:19","channel":"UPI"},{"tx_id":"TX0161247","src":"ACC22497670","dst":"ACC63934649","amount":397367.0,"currency":"INR","timestamp":"2025-09-13T13:34:32","channel":"RTGS"},{"tx_id":"TX0030545","src":"ACC32648173","dst":"ACC63934649","amount":24475.27,"currency":"INR","timestamp":"2025-09-14T06:43:06","channel":"IMPS"},{"tx_id":"TX0130775","src":"ACC63934649","dst":"ACC39592035","amount":2199.85,"currency":"INR","timestamp":"2025-09-14T13:07:15","channel":"NEFT"},{"tx_id":"TX0130827","src":"ACC63934649","dst":"ACC88563903","amount":40532.32,"currency":"INR","timestamp":"2025-09-14T21:52:48","channel":"RTGS"}]},"gt":{"case_id":"case_062","pattern_tx_ids":["TX0161241","TX0161242","TX0161243","TX0161244","TX0161245","TX0161246","TX0161247"],"K":[["FOCAL","ACC63934649"],["CP","ACC62790744"],["CP","ACC57488395"],["CP","ACC55650450"],["CP","ACC51462090"],["CP","ACC99902337"],["CP","ACC22497670"],["TX","TX0161241"],["TX","TX0161242"],["TX","TX0161243"],["TX","TX0161244"],["TX","TX0161245"],["TX","TX0161246"],["TX","TX0161247"],["AGG","AGG_TXAMT","TX0161241",439838.0,null],["AGG","AGG_TXAMT","TX0161247",397367.0,null],["WINDOW","2025-09-01","2025-09-13"]],"counterparties":["ACC62790744","ACC57488395","ACC55650450","ACC51462090","ACC99902337","ACC22497670"]},"t_narrative":"This report concerns focal account ACC63934649 (Lotus Federal Bank, IN-KL). Funds departing this account traversed 6 intermediary accounts held at Gangetic Union Bank, Kaveri Cooperative Bank, Lotus Federal Bank, Thar Exchange Bank before returning to the focal account, forming a closed cycle. The full sequence of 7 transfers is enumerated below in chronological order, each cited by its transaction identifier. On 2025-09-01, ACC63934649 transferred INR 439,838 to ACC62790744 via IMPS (TX0161241). On 2025-09-02, ACC62790744 transferred INR 429,967 to ACC57488395 via RTGS (TX0161242). On 2025-09-05, ACC57488395 transferred INR 421,342 to ACC55650450 via IMPS (TX0161243). On 2025-09-07, ACC55650450 transferred INR 414,818 to ACC51462090 via NEFT (TX0161244). On 2025-09-09, ACC51462090 transferred INR 410,612 to ACC99902337 via NEFT (TX0161245). On 2025-09-12, ACC99902337 transferred INR 407,878 to ACC22497670 via NEFT (TX0161246). On 2025-09-13, ACC22497670 transferred INR 397,367 to ACC63934649 via RTGS (TX0161247). The originating debit (TX0161241) moved INR 439,838 out of ACC63934649. The terminal credit (TX0161247) returned INR 397,367 to ACC63934649, closing the loop. All pattern activity occurred between 2025-09-01 and 2025-09-13. The observed pattern is consistent with the cycle typology assigned by the upstream detector.","t_manifest":[["ENTITY","ACC63934649"],["INST","Lotus Federal Bank"],["INST","Gangetic Union Bank"],["INST","Kaveri Cooperative Bank"],["INST","Lotus Federal Bank"],["INST","Thar Exchange Bank"],["ORDER","TX0161241","TX0161242"],["ORDER","TX0161242","TX0161243"],["ORDER","TX0161243","TX0161244"],["ORDER","TX0161244","TX0161245"],["ORDER","TX0161245","TX0161246"],["ORDER","TX0161246","TX0161247"],["ENTITY","ACC63934649"],["ENTITY","ACC62790744"],["VALUE","TX0161241",43983800],["TEMPORAL","TX0161241","2025-09-01"],["REL","ACC63934649","ACC62790744","TX0161241"],["CHANNEL","TX0161241","IMPS"],["ENTITY","ACC62790744"],["ENTITY","ACC57488395"],["VALUE","TX0161242",42996700],["TEMPORAL","TX0161242","2025-09-02"],["REL","ACC62790744","ACC57488395","TX0161242"],["CHANNEL","TX0161242","RTGS"],["ENTITY","ACC57488395"],["ENTITY","ACC55650450"],["VALUE","TX0161243",42134200],["TEMPORAL","TX0161243","2025-09-05"],["REL","ACC57488395","ACC55650450","TX0161243"],["CHANNEL","TX0161243","IMPS"],["ENTITY","ACC55650450"],["ENTITY","ACC51462090"],["VALUE","TX0161244",41481800],["TEMPORAL","TX0161244","2025-09-07"],["REL","ACC55650450","ACC51462090","TX0161244"],["CHANNEL","TX0161244","NEFT"],["ENTITY","ACC51462090"],["ENTITY","ACC99902337"],["VALUE","TX0161245",41061200],["TEMPORAL","TX0161245","2025-09-09"],["REL","ACC51462090","ACC99902337","TX0161245"],["CHANNEL","TX0161245","NEFT"],["ENTITY","ACC99902337"],["ENTITY","ACC22497670"],["VALUE","TX0161246",40787800],["TEMPORAL","TX0161246","2025-09-12"],["REL","ACC99902337","ACC22497670","TX0161246"],["CHANNEL","TX0161246","NEFT"],["ENTITY","ACC22497670"],["ENTITY","ACC63934649"],["VALUE","TX0161247",39736700],["TEMPORAL","TX0161247","2025-09-13"],["REL","ACC22497670","ACC63934649","TX0161247"],["CHANNEL","TX0161247","RTGS"],["ENTITY","ACC63934649"],["AGG_TXAMT","TX0161241",43983800],["ENTITY","ACC63934649"],["AGG_TXAMT","TX0161247",39736700],["WINDOW","2025-09-01","2025-09-13"],["INFER","cycle"]]},{"evidence":{"case_id":"case_104","focal_account":"ACC61670345","detector_typology":"scatter_gather","window":{"start":"2025-08-12","end":"2025-08-16"},"nodes":[{"account_id":"ACC15663839","institution":"Harbour Commercial Bank","jurisdiction":"IN-TN"},{"account_id":"ACC21829855","institution":"Deccan Trust Bank","jurisdiction":"IN-TG"},{"account_id":"ACC34473646","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"},{"account_id":"ACC35256682","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"},{"account_id":"ACC37960685","institution":"Vindhya Capital Bank","jurisdiction":"IN-MP"},{"account_id":"ACC41796471","institution":"Aravalli Finance Bank","jurisdiction":"IN-RJ"},{"account_id":"ACC42088772","institution":"Sunrise National Bank","jurisdiction":"IN-MH"},{"account_id":"ACC45331886","institution":"Sunrise National Bank","jurisdiction":"IN-MH"},{"account_id":"ACC45608398","institution":"Gangetic Union Bank","jurisdiction":"IN-UP"},{"account_id":"ACC50693209","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"},{"account_id":"ACC51367463","institution":"Vindhya Capital Bank","jurisdiction":"IN-MP"},{"account_id":"ACC60464783","institution":"Peninsular Mercantile Bank","jurisdiction":"IN-GJ"},{"account_id":"ACC61670345","institution":"Gangetic Union Bank","jurisdiction":"IN-UP"},{"account_id":"ACC69479338","institution":"Vindhya Capital Bank","jurisdiction":"IN-MP"},{"account_id":"ACC79197553","institution":"Sunrise National Bank","jurisdiction":"IN-MH"},{"account_id":"ACC88759061","institution":"Aravalli Finance Bank","jurisdiction":"IN-RJ"},{"account_id":"ACC94378806","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"},{"account_id":"ACC98049228","institution":"Deccan Trust Bank","jurisdiction":"IN-TG"},{"account_id":"ACC99068297","institution":"Thar Exchange Bank","jurisdiction":"IN-RJ"}],"transactions":[{"tx_id":"TX0049311","src":"ACC61670345","dst":"ACC42088772","amount":11695.4,"currency":"INR","timestamp":"2025-08-11T14:13:17","channel":"NEFT"},{"tx_id":"TX0161598","src":"ACC61670345","dst":"ACC50693209","amount":48701.0,"currency":"INR","timestamp":"2025-08-12T08:06:55","channel":"IMPS"},{"tx_id":"TX0049377","src":"ACC61670345","dst":"ACC15663839","amount":4412.43,"currency":"INR","timestamp":"2025-08-12T15:50:06","channel":"INTRA"},{"tx_id":"TX0161596","src":"ACC61670345","dst":"ACC94378806","amount":70805.0,"currency":"INR","timestamp":"2025-08-12T16:13:27","channel":"NEFT"},{"tx_id":"TX0161604","src":"ACC61670345","dst":"ACC45608398","amount":55483.0,"currency":"INR","timestamp":"2025-08-12T16:34:14","channel":"UPI"},{"tx_id":"TX0161600","src":"ACC61670345","dst":"ACC34473646","amount":96781.0,"currency":"INR","timestamp":"2025-08-12T19:39:14","channel":"IMPS"},{"tx_id":"TX0161602","src":"ACC61670345","dst":"ACC60464783","amount":99316.0,"currency":"INR","timestamp":"2025-08-12T19:50:24","channel":"UPI"},{"tx_id":"TX0161594","src":"ACC61670345","dst":"ACC21829855","amount":100216.0,"currency":"INR","timestamp":"2025-08-13T14:09:07","channel":"UPI"},{"tx_id":"TX0161606","src":"ACC61670345","dst":"ACC99068297","amount":73621.0,"currency":"INR","timestamp":"2025-08-13T14:10:54","channel":"UPI"},{"tx_id":"TX0012334","src":"ACC98049228","dst":"ACC61670345","amount":12574.69,"currency":"INR","timestamp":"2025-08-13T15:51:58","channel":"UPI"},{"tx_id":"TX0049379","src":"ACC61670345","dst":"ACC45331886","amount":612.33,"currency":"INR","timestamp":"2025-08-13T17:44:10","channel":"INTRA"},{"tx_id":"TX0161603","src":"ACC60464783","dst":"ACC51367463","amount":94994.0,"currency":"INR","timestamp":"2025-08-13T23:18:02","channel":"IMPS"},{"tx_id":"TX0049327","src":"ACC61670345","dst":"ACC88759061","amount":2169.37,"currency":"INR","timestamp":"2025-08-14T10:12:36","channel":"IMPS"},{"tx_id":"TX0161599","src":"ACC50693209","dst":"ACC51367463","amount":47117.0,"currency":"INR","timestamp":"2025-08-14T13:37:21","channel":"NEFT"},{"tx_id":"TX0161597","src":"ACC94378806","dst":"ACC51367463","amount":68380.0,"currency":"INR","timestamp":"2025-08-14T17:36:12","channel":"IMPS"},{"tx_id":"TX0161595","src":"ACC21829855","dst":"ACC51367463","amount":98341.0,"currency":"INR","timestamp":"2025-08-14T19:18:10","channel":"IMPS"},{"tx_id":"TX0161601","src":"ACC34473646","dst":"ACC51367463","amount":94113.0,"currency":"INR","timestamp":"2025-08-14T20:17:09","channel":"NEFT"},{"tx_id":"TX0049371","src":"ACC61670345","dst":"ACC35256682","amount":757.93,"currency":"INR","timestamp":"2025-08-15T16:23:43","channel":"UPI"},{"tx_id":"TX0161605","src":"ACC45608398","dst":"ACC51367463","amount":54793.0,"currency":"INR","timestamp":"2025-08-15T17:10:56","channel":"NEFT"},{"tx_id":"TX0144240","src":"ACC79197553","dst":"ACC61670345","amount":19218.53,"currency":"INR","timestamp":"2025-08-16T08:46:56","channel":"RTGS"},{"tx_id":"TX0030126","src":"ACC37960685","dst":"ACC61670345","amount":4297.9,"currency":"INR","timestamp":"2025-08-16T09:20:54","channel":"IMPS"},{"tx_id":"TX0049296","src":"ACC61670345","dst":"ACC41796471","amount":24197.64,"currency":"INR","timestamp":"2025-08-16T17:45:30","channel":"IMPS"},{"tx_id":"TX0161607","src":"ACC99068297","dst":"ACC51367463","amount":70141.0,"currency":"INR","timestamp":"2025-08-16T19:14:10","channel":"IMPS"},{"tx_id":"TX0049362","src":"ACC61670345","dst":"ACC69479338","amount":10329.13,"currency":"INR","timestamp":"2025-08-17T16:04:06","channel":"IMPS"}]},"gt":{"case_id":"case_104","pattern_tx_ids":["TX0161598","TX0161596","TX0161604","TX0161600","TX0161602","TX0161594","TX0161606","TX0161603","TX0161599","TX0161597","TX0161595","TX0161601","TX0161605","TX0161607"],"K":[["FOCAL","ACC61670345"],["CP","ACC21829855"],["CP","ACC94378806"],["CP","ACC50693209"],["CP","ACC34473646"],["CP","ACC60464783"],["CP","ACC45608398"],["CP","ACC99068297"],["CP","ACC51367463"],["TX","TX0161598"],["TX","TX0161596"],["TX","TX0161604"],["TX","TX0161600"],["TX","TX0161602"],["TX","TX0161594"],["TX","TX0161606"],["TX","TX0161603"],["TX","TX0161599"],["TX","TX0161597"],["TX","TX0161595"],["TX","TX0161601"],["TX","TX0161605"],["TX","TX0161607"],["AGG","AGG_TOTAL_OUT","ACC61670345",544923.0,7],["AGG","AGG_TOTAL_IN","ACC51367463",527879.0,7],["WINDOW","2025-08-12","2025-08-16"]],"counterparties":["ACC21829855","ACC94378806","ACC50693209","ACC34473646","ACC60464783","ACC45608398","ACC99068297","ACC51367463"]},"t_narrative":"This report concerns focal account ACC61670345 (Gangetic Union Bank, IN-UP). Funds were dispersed from ACC61670345 across 7 intermediary accounts and subsequently re-consolidated into ACC51367463, enumerated below in chronological order. On 2025-08-12, ACC61670345 transferred INR 48,701 to ACC50693209 via IMPS (TX0161598). On 2025-08-12, ACC61670345 transferred INR 70,805 to ACC94378806 via NEFT (TX0161596). On 2025-08-12, ACC61670345 transferred INR 55,483 to ACC45608398 via UPI (TX0161604). On 2025-08-12, ACC61670345 transferred INR 96,781 to ACC34473646 via IMPS (TX0161600). On 2025-08-12, ACC61670345 transferred INR 99,316 to ACC60464783 via UPI (TX0161602). On 2025-08-13, ACC61670345 transferred INR 100,216 to ACC21829855 via UPI (TX0161594). On 2025-08-13, ACC61670345 transferred INR 73,621 to ACC99068297 via UPI (TX0161606). On 2025-08-13, ACC60464783 transferred INR 94,994 to ACC51367463 via IMPS (TX0161603). On 2025-08-14, ACC50693209 transferred INR 47,117 to ACC51367463 via NEFT (TX0161599). On 2025-08-14, ACC94378806 transferred INR 68,380 to ACC51367463 via IMPS (TX0161597). On 2025-08-14, ACC21829855 transferred INR 98,341 to ACC51367463 via IMPS (TX0161595). On 2025-08-14, ACC34473646 transferred INR 94,113 to ACC51367463 via NEFT (TX0161601). On 2025-08-15, ACC45608398 transferred INR 54,793 to ACC51367463 via NEFT (TX0161605). On 2025-08-16, ACC99068297 transferred INR 70,141 to ACC51367463 via IMPS (TX0161607). In total, INR 544,923 was debited from ACC61670345 across 7 outbound transactions. In total, INR 527,879 was credited to ACC51367463 across 7 inbound transactions. All pattern activity occurred between 2025-08-12 and 2025-08-16. The observed pattern is consistent with the scatter-gather typology assigned by the upstream detector.","t_manifest":[["ENTITY","ACC61670345"],["INST","Gangetic Union Bank"],["ENTITY","ACC61670345"],["ENTITY","ACC51367463"],["ORDER","TX0161598","TX0161596"],["ORDER","TX0161596","TX0161604"],["ORDER","TX0161604","TX0161600"],["ORDER","TX0161600","TX0161602"],["ORDER","TX0161602","TX0161594"],["ORDER","TX0161594","TX0161606"],["ORDER","TX0161606","TX0161603"],["ORDER","TX0161603","TX0161599"],["ORDER","TX0161599","TX0161597"],["ORDER","TX0161597","TX0161595"],["ORDER","TX0161595","TX0161601"],["ORDER","TX0161601","TX0161605"],["ORDER","TX0161605","TX0161607"],["ENTITY","ACC61670345"],["ENTITY","ACC50693209"],["VALUE","TX0161598",4870100],["TEMPORAL","TX0161598","2025-08-12"],["REL","ACC61670345","ACC50693209","TX0161598"],["CHANNEL","TX0161598","IMPS"],["ENTITY","ACC61670345"],["ENTITY","ACC94378806"],["VALUE","TX0161596",7080500],["TEMPORAL","TX0161596","2025-08-12"],["REL","ACC61670345","ACC94378806","TX0161596"],["CHANNEL","TX0161596","NEFT"],["ENTITY","ACC61670345"],["ENTITY","ACC45608398"],["VALUE","TX0161604",5548300],["TEMPORAL","TX0161604","2025-08-12"],["REL","ACC61670345","ACC45608398","TX0161604"],["CHANNEL","TX0161604","UPI"],["ENTITY","ACC61670345"],["ENTITY","ACC34473646"],["VALUE","TX0161600",9678100],["TEMPORAL","TX0161600","2025-08-12"],["REL","ACC61670345","ACC34473646","TX0161600"],["CHANNEL","TX0161600","IMPS"],["ENTITY","ACC61670345"],["ENTITY","ACC60464783"],["VALUE","TX0161602",9931600],["TEMPORAL","TX0161602","2025-08-12"],["REL","ACC61670345","ACC60464783","TX0161602"],["CHANNEL","TX0161602","UPI"],["ENTITY","ACC61670345"],["ENTITY","ACC21829855"],["VALUE","TX0161594",10021600],["TEMPORAL","TX0161594","2025-08-13"],["REL","ACC61670345","ACC21829855","TX0161594"],["CHANNEL","TX0161594","UPI"],["ENTITY","ACC61670345"],["ENTITY","ACC99068297"],["VALUE","TX0161606",7362100],["TEMPORAL","TX0161606","2025-08-13"],["REL","ACC61670345","ACC99068297","TX0161606"],["CHANNEL","TX0161606","UPI"],["ENTITY","ACC60464783"],["ENTITY","ACC51367463"],["VALUE","TX0161603",9499400],["TEMPORAL","TX0161603","2025-08-13"],["REL","ACC60464783","ACC51367463","TX0161603"],["CHANNEL","TX0161603","IMPS"],["ENTITY","ACC50693209"],["ENTITY","ACC51367463"],["VALUE","TX0161599",4711700],["TEMPORAL","TX0161599","2025-08-14"],["REL","ACC50693209","ACC51367463","TX0161599"],["CHANNEL","TX0161599","NEFT"],["ENTITY","ACC94378806"],["ENTITY","ACC51367463"],["VALUE","TX0161597",6838000],["TEMPORAL","TX0161597","2025-08-14"],["REL","ACC94378806","ACC51367463","TX0161597"],["CHANNEL","TX0161597","IMPS"],["ENTITY","ACC21829855"],["ENTITY","ACC51367463"],["VALUE","TX0161595",9834100],["TEMPORAL","TX0161595","2025-08-14"],["REL","ACC21829855","ACC51367463","TX0161595"],["CHANNEL","TX0161595","IMPS"],["ENTITY","ACC34473646"],["ENTITY","ACC51367463"],["VALUE","TX0161601",9411300],["TEMPORAL","TX0161601","2025-08-14"],["REL","ACC34473646","ACC51367463","TX0161601"],["CHANNEL","TX0161601","NEFT"],["ENTITY","ACC45608398"],["ENTITY","ACC51367463"],["VALUE","TX0161605",5479300],["TEMPORAL","TX0161605","2025-08-15"],["REL","ACC45608398","ACC51367463","TX0161605"],["CHANNEL","TX0161605","NEFT"],["ENTITY","ACC99068297"],["ENTITY","ACC51367463"],["VALUE","TX0161607",7014100],["TEMPORAL","TX0161607","2025-08-16"],["REL","ACC99068297","ACC51367463","TX0161607"],["CHANNEL","TX0161607","IMPS"],["AGG_TOTAL_OUT","ACC61670345",54492300,7],["AGG_TOTAL_IN","ACC51367463",52787900,7],["WINDOW","2025-08-12","2025-08-16"],["INFER","scatter-gather"]]},{"evidence":{"case_id":"case_124","focal_account":"ACC58331697","detector_typology":"layered_chain","window":{"start":"2025-09-07","end":"2025-09-13"},"nodes":[{"account_id":"ACC16401428","institution":"Peninsular Mercantile Bank","jurisdiction":"IN-GJ"},{"account_id":"ACC17068021","institution":"Thar Exchange Bank","jurisdiction":"IN-RJ"},{"account_id":"ACC18980726","institution":"Coromandel Savings Bank","jurisdiction":"IN-AP"},{"account_id":"ACC19816400","institution":"Peninsular Mercantile Bank","jurisdiction":"IN-GJ"},{"account_id":"ACC38522291","institution":"Thar Exchange Bank","jurisdiction":"IN-RJ"},{"account_id":"ACC46920258","institution":"Thar Exchange Bank","jurisdiction":"IN-RJ"},{"account_id":"ACC58331697","institution":"Peninsular Mercantile Bank","jurisdiction":"IN-GJ"},{"account_id":"ACC68931821","institution":"Kaveri Cooperative Bank","jurisdiction":"IN-KA"},{"account_id":"ACC73565840","institution":"Kaveri Cooperative Bank","jurisdiction":"IN-KA"},{"account_id":"ACC80881649","institution":"Lotus Federal Bank","jurisdiction":"IN-KL"},{"account_id":"ACC85600621","institution":"Deccan Trust Bank","jurisdiction":"IN-TG"},{"account_id":"ACC88839856","institution":"Sunrise National Bank","jurisdiction":"IN-MH"},{"account_id":"ACC97983916","institution":"Gangetic Union Bank","jurisdiction":"IN-UP"}],"transactions":[{"tx_id":"TX0161831","src":"ACC58331697","dst":"ACC38522291","amount":634071.0,"currency":"INR","timestamp":"2025-09-07T11:42:40","channel":"NEFT"},{"tx_id":"TX0105951","src":"ACC46920258","dst":"ACC58331697","amount":8873.87,"currency":"INR","timestamp":"2025-09-07T14:06:39","channel":"IMPS"},{"tx_id":"TX0161832","src":"ACC38522291","dst":"ACC88839856","amount":619320.0,"currency":"INR","timestamp":"2025-09-08T11:39:19","channel":"RTGS"},{"tx_id":"TX0054084","src":"ACC58331697","dst":"ACC68931821","amount":784.7,"currency":"INR","timestamp":"2025-09-09T16:50:34","channel":"UPI"},{"tx_id":"TX0161833","src":"ACC88839856","dst":"ACC19816400","amount":612168.0,"currency":"INR","timestamp":"2025-09-10T10:11:27","channel":"RTGS"},{"tx_id":"TX0161834","src":"ACC19816400","dst":"ACC16401428","amount":599641.0,"currency":"INR","timestamp":"2025-09-11T10:54:23","channel":"RTGS"},{"tx_id":"TX0033692","src":"ACC97983916","dst":"ACC58331697","amount":12535.6,"currency":"INR","timestamp":"2025-09-11T16:32:36","channel":"NEFT"},{"tx_id":"TX0070295","src":"ACC85600621","dst":"ACC58331697","amount":48085.71,"currency":"INR","timestamp":"2025-09-13T06:58:22","channel":"UPI"},{"tx_id":"TX0161835","src":"ACC16401428","dst":"ACC17068021","amount":588122.0,"currency":"INR","timestamp":"2025-09-13T11:31:02","channel":"RTGS"},{"tx_id":"TX0004698","src":"ACC80881649","dst":"ACC58331697","amount":2170.73,"currency":"INR","timestamp":"2025-09-14T16:22:20","channel":"NEFT"},{"tx_id":"TX0115278","src":"ACC18980726","dst":"ACC58331697","amount":4406.13,"currency":"INR","timestamp":"2025-09-14T18:14:13","channel":"IMPS"},{"tx_id":"TX0054040","src":"ACC58331697","dst":"ACC73565840","amount":103942.76,"currency":"INR","timestamp":"2025-09-14T21:06:18","channel":"NEFT"}]},"gt":{"case_id":"case_124","pattern_tx_ids":["TX0161831","TX0161832","TX0161833","TX0161834","TX0161835"],"K":[["FOCAL","ACC58331697"],["CP","ACC38522291"],["CP","ACC88839856"],["CP","ACC19816400"],["CP","ACC16401428"],["CP","ACC17068021"],["TX","TX0161831"],["TX","TX0161832"],["TX","TX0161833"],["TX","TX0161834"],["TX","TX0161835"],["AGG","AGG_TXAMT","TX0161831",634071.0,null],["AGG","AGG_TXAMT","TX0161835",588122.0,null],["WINDOW","2025-09-07","2025-09-13"]],"counterparties":["ACC38522291","ACC88839856","ACC19816400","ACC16401428","ACC17068021"]},"t_narrative":"This report concerns focal account ACC58331697 (Peninsular Mercantile Bank, IN-GJ). Funds departing this account traversed 5 downstream accounts held at Peninsular Mercantile Bank, Sunrise National Bank, Thar Exchange Bank in a sequential pass-through toward a terminal beneficiary. The full sequence of 5 transfers is enumerated below in chronological order, each cited by its transaction identifier. On 2025-09-07, ACC58331697 transferred INR 634,071 to ACC38522291 via NEFT (TX0161831). On 2025-09-08, ACC38522291 transferred INR 619,320 to ACC88839856 via RTGS (TX0161832). On 2025-09-10, ACC88839856 transferred INR 612,168 to ACC19816400 via RTGS (TX0161833). On 2025-09-11, ACC19816400 transferred INR 599,641 to ACC16401428 via RTGS (TX0161834). On 2025-09-13, ACC16401428 transferred INR 588,122 to ACC17068021 via RTGS (TX0161835). The originating debit (TX0161831) moved INR 634,071 out of ACC58331697. The terminal credit (TX0161835) delivered INR 588,122 to ACC17068021. All pattern activity occurred between 2025-09-07 and 2025-09-13. The observed pattern is consistent with the layered chain typology assigned by the upstream detector.","t_manifest":[["ENTITY","ACC58331697"],["INST","Peninsular Mercantile Bank"],["INST","Peninsular Mercantile Bank"],["INST","Sunrise National Bank"],["INST","Thar Exchange Bank"],["ORDER","TX0161831","TX0161832"],["ORDER","TX0161832","TX0161833"],["ORDER","TX0161833","TX0161834"],["ORDER","TX0161834","TX0161835"],["ENTITY","ACC58331697"],["ENTITY","ACC38522291"],["VALUE","TX0161831",63407100],["TEMPORAL","TX0161831","2025-09-07"],["REL","ACC58331697","ACC38522291","TX0161831"],["CHANNEL","TX0161831","NEFT"],["ENTITY","ACC38522291"],["ENTITY","ACC88839856"],["VALUE","TX0161832",61932000],["TEMPORAL","TX0161832","2025-09-08"],["REL","ACC38522291","ACC88839856","TX0161832"],["CHANNEL","TX0161832","RTGS"],["ENTITY","ACC88839856"],["ENTITY","ACC19816400"],["VALUE","TX0161833",61216800],["TEMPORAL","TX0161833","2025-09-10"],["REL","ACC88839856","ACC19816400","TX0161833"],["CHANNEL","TX0161833","RTGS"],["ENTITY","ACC19816400"],["ENTITY","ACC16401428"],["VALUE","TX0161834",59964100],["TEMPORAL","TX0161834","2025-09-11"],["REL","ACC19816400","ACC16401428","TX0161834"],["CHANNEL","TX0161834","RTGS"],["ENTITY","ACC16401428"],["ENTITY","ACC17068021"],["VALUE","TX0161835",58812200],["TEMPORAL","TX0161835","2025-09-13"],["REL","ACC16401428","ACC17068021","TX0161835"],["CHANNEL","TX0161835","RTGS"],["ENTITY","ACC58331697"],["AGG_TXAMT","TX0161831",63407100],["ENTITY","ACC17068021"],["AGG_TXAMT","TX0161835",58812200],["WINDOW","2025-09-07","2025-09-13"],["INFER","layered chain"]]}];

const GEN_PROMPT = `You are drafting the narrative section of a suspicious transaction report for a financial-intelligence reviewer.

Evidence (JSON): a case subgraph with a focal account, node table, transaction table, detector typology, and active window.

Write a narrative of 150-400 words that:
1. States the focal account and its institution.
2. Describes the suspicious pattern consistent with the detector typology.
3. Cites every transaction you mention by its transaction identifier (TXnnnnnnn).
4. States dates as YYYY-MM-DD, amounts in INR, and the active window.
5. Uses ONLY facts present in the evidence JSON. Do not invent accounts, amounts, dates, channels, or relationships. Do not speculate beyond one sentence noting consistency with the assigned typology.

Evidence:
`;

const EXTRACT_PROMPT = `You are a claim extractor for suspicious-transaction-report narratives. Read the narrative excerpt and output ONLY a JSON array of claims, no prose, no markdown. Each claim is an object {"type": T, "args": [...]} with T one of:
ENTITY [account_id] ; INST [institution_name] ; VALUE [tx_id, amount_in_paise_integer] ; TEMPORAL [tx_id, "YYYY-MM-DD"] ; REL [src_account, dst_account, tx_id] ; CHANNEL [tx_id, channel] ; ORDER [tx_id_a, tx_id_b] ; AGG_TXAMT [tx_id, amount_in_paise_integer] ; AGG_TOTAL_IN [account_id, amount_in_paise_integer, count] ; AGG_TOTAL_OUT [account_id, amount_in_paise_integer, count] ; WINDOW ["YYYY-MM-DD","YYYY-MM-DD"] ; INFER [typology_string].
Amounts are INR paise: multiply stated rupees by 100. Extract every claim the excerpt commits to; do not add claims it does not make.

Narrative excerpt:
`;

// ------------------------- deterministic matcher (JS port) -----------------

const CODE_OF = { ENTITY: "H1", INST: "H1", VALUE: "H2", AGG_TXAMT: "H2",
  AGG_TOTAL_IN: "H2", AGG_TOTAL_OUT: "H2", CHANNEL: "H2", TEMPORAL: "H3",
  WINDOW: "H3", ORDER: "H3", REL: "H4" };

function matchClaims(claims, ev, mode) {
  const nodes = new Set(ev.nodes.map((n) => n.account_id));
  const insts = new Set(ev.nodes.map((n) => n.institution));
  const txm = {};
  ev.transactions.forEach((t) => { txm[t.tx_id] = t; });
  const cited = new Set();
  claims.forEach((c) => {
    if (["VALUE", "TEMPORAL", "REL", "CHANNEL"].includes(c.type) && txm[c.args[c.type === "REL" ? 2 : 0]])
      cited.add(c.type === "REL" ? c.args[2] : c.args[0]);
  });
  const minor = (amt) => Math.round(amt * 100);
  const check = (c) => {
    const a = c.args, t = c.type;
    if (t === "ENTITY") return nodes.has(a[0]);
    if (t === "INST") return insts.has(a[0]);
    if (t === "VALUE" || t === "AGG_TXAMT")
      return txm[a[0]] && minor(txm[a[0]].amount) === Number(a[1]);
    if (t === "TEMPORAL") return txm[a[0]] && txm[a[0]].timestamp.slice(0, 10) === a[1];
    if (t === "REL") return txm[a[2]] && txm[a[2]].src === a[0] && txm[a[2]].dst === a[1];
    if (t === "CHANNEL") return txm[a[0]] && txm[a[0]].channel === a[1];
    if (t === "ORDER") {
      const x = txm[a[0]], y = txm[a[1]];
      if (!x || !y) return false;
      return mode === "EXT" ? x.timestamp < y.timestamp
                            : x.timestamp.slice(0, 10) <= y.timestamp.slice(0, 10);
    }
    if (t === "AGG_TOTAL_IN" || t === "AGG_TOTAL_OUT") {
      const key = t === "AGG_TOTAL_IN" ? "dst" : "src";
      const sel = [...cited].map((i) => txm[i]).filter((x) => x[key] === a[0]);
      const sum = sel.reduce((s, x) => s + minor(x.amount), 0);
      return sel.length === Number(a[2]) && sum === Number(a[1]);
    }
    if (t === "WINDOW") return a[0] === ev.window.start && a[1] === ev.window.end;
    return false;
  };
  const verdicts = [];
  let nChk = 0, nSup = 0;
  const errors = {};
  claims.forEach((c) => {
    if (c.type === "INFER") { verdicts.push({ c, v: "INFERENTIAL" }); return; }
    if (mode === "BASE" && (c.type === "CHANNEL" || c.type === "ORDER")) {
      verdicts.push({ c, v: "EXCLUDED" }); return;
    }
    nChk += 1;
    if (check(c)) { nSup += 1; verdicts.push({ c, v: "SUPPORTED" }); }
    else {
      const code = CODE_OF[c.type] || "H2";
      errors[code] = (errors[code] || 0) + 1;
      verdicts.push({ c, v: code });
    }
  });
  return { verdicts, nChk, nSup, errors, cited,
           GP: nChk ? nSup / nChk : null };
}

function evidenceRecall(K, verdicts) {
  const sup = verdicts.filter((x) => x.v === "SUPPORTED").map((x) => x.c);
  const supTx = new Set(), supEnt = new Set();
  sup.forEach((c) => {
    if (["VALUE", "TEMPORAL", "REL", "CHANNEL", "AGG_TXAMT"].includes(c.type))
      supTx.add(c.type === "REL" ? c.args[2] : c.args[0]);
    if (c.type === "ENTITY") supEnt.add(c.args[0]);
  });
  let covered = 0; const misses = [];
  K.forEach((k) => {
    let ok = false;
    if (k[0] === "FOCAL" || k[0] === "CP")
      ok = supEnt.has(k[1]) || sup.some((c) => c.type === "REL" && (c.args[0] === k[1] || c.args[1] === k[1]));
    else if (k[0] === "TX") ok = supTx.has(k[1]);
    else if (k[0] === "AGG") {
      const kind = k[1];
      ok = kind === "AGG_TXAMT"
        ? sup.some((c) => c.type === "AGG_TXAMT" && c.args[0] === k[2])
        : sup.some((c) => c.type === kind && c.args[0] === k[2]);
    } else if (k[0] === "WINDOW") ok = sup.some((c) => c.type === "WINDOW");
    if (ok) covered += 1; else misses.push(k);
  });
  return { ER: covered / K.length, misses };
}

function scoreCase(claims, kase, mode) {
  const m = matchClaims(claims, kase.evidence, mode);
  const { ER, misses } = evidenceRecall(kase.gt.K, m.verdicts);
  const errors = { ...m.errors };
  if (misses.length) errors.O1 = misses.length;
  const GP = m.GP;
  const GF1 = GP === null ? null : GP + ER > 0 ? (2 * GP * ER) / (GP + ER) : 0;
  return { GP, ER, GF1, errors, verdicts: m.verdicts, misses, nChk: m.nChk };
}

// ------------------------------ live model calls ----------------------------

async function callClaude(prompt) {
  const r = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model: "claude-sonnet-4-6", max_tokens: 1000,
      temperature: 0, messages: [{ role: "user", content: prompt }] }),
  });
  const data = await r.json();
  if (!data.content) throw new Error(JSON.stringify(data).slice(0, 200));
  return data.content.map((b) => (b.type === "text" ? b.text : "")).join("");
}

function chunks(text, n = 5) {
  const sents = text.trim().split(/(?<=\.)\s+/);
  const out = [];
  for (let i = 0; i < sents.length; i += n) out.push(sents.slice(i, i + n).join(" "));
  return out;
}

async function extractClaims(narrative, onStep) {
  const parts = chunks(narrative);
  const claims = []; let failures = 0;
  for (let i = 0; i < parts.length; i++) {
    onStep(`Extracting claims ${i + 1}/${parts.length}`);
    let raw = await callClaude(EXTRACT_PROMPT + parts[i]);
    const s = raw.indexOf("["), e = raw.lastIndexOf("]");
    if (s >= 0 && e > s) raw = raw.slice(s, e + 1);
    try {
      const arr = JSON.parse(raw);
      arr.forEach((c) => { if (c && c.type && Array.isArray(c.args)) claims.push(c); });
    } catch { failures += 1; }
  }
  return { claims, failures };
}

// --------------------------------- UI --------------------------------------

const INK = "#16211C", PAPER = "#FAFAF7", RULE = "#D9DCD4",
  TEAL = "#0E6B5C", ALARM = "#A63D2F", AMBER = "#8A6100", MUTE = "#6B7370";

const CHIP = {
  SUPPORTED: { bg: "#E5F0ED", fg: TEAL, label: "SUPPORTED" },
  INFERENTIAL: { bg: "#EEEFEA", fg: MUTE, label: "INFER" },
  EXCLUDED: { bg: "#EEEFEA", fg: MUTE, label: "EXCLUDED" },
  H1: { bg: "#F4E4E1", fg: ALARM, label: "H1 ENTITY" },
  H2: { bg: "#F4E4E1", fg: ALARM, label: "H2 VALUE" },
  H3: { bg: "#F4E4E1", fg: ALARM, label: "H3 TIME" },
  H4: { bg: "#F4E4E1", fg: ALARM, label: "H4 REL" },
  O1: { bg: "#F2EBDA", fg: AMBER, label: "O1 OMIT" },
};

const TYP_LABEL = { fan_in: "FAN-IN", fan_out: "FAN-OUT", cycle: "CYCLE",
  scatter_gather: "SCATTER-GATHER", layered_chain: "LAYERED CHAIN" };

function fmtPct(x) { return x === null || x === undefined ? "—" : (100 * x).toFixed(1); }

function Metric({ label, value }) {
  return (
    <div className="flex flex-col items-end">
      <span className="" style={{ fontSize: 10, letterSpacing: "0.18em", color: MUTE }}>{label}</span>
      <span className="font-mono text-2xl tabular-nums" style={{ color: INK }}>{fmtPct(value)}</span>
    </div>
  );
}

function ClaimText({ c }) {
  return (
    <span className="font-mono" style={{ fontSize: 11, color: INK }}>
      <span style={{ color: MUTE }}>{c.type}</span> {c.args.map(String).join(" · ")}
    </span>
  );
}

export default function App() {
  const [sel, setSel] = useState(0);
  const [mode, setMode] = useState("EXT");
  const [tab, setTab] = useState("run");
  const [status, setStatus] = useState("Idle — select a case and run the arm.");
  const [busy, setBusy] = useState(false);
  const [results, setResults] = useState({});   // case_id -> {narrative, claims, score, failures}
  const [agree, setAgree] = useState({});       // case_id -> {precision, recall, missing, spurious}
  const abortRef = useRef(false);

  const kase = CASES[sel];
  const res = results[kase.evidence.case_id];
  const ag = agree[kase.evidence.case_id];

  async function runOne(idx) {
    const k = CASES[idx];
    const cid = k.evidence.case_id;
    setBusy(true);
    try {
      setStatus(`${cid}: generating narrative (claude-sonnet-4-6, temp 0)…`);
      const narrative = await callClaude(GEN_PROMPT + JSON.stringify(k.evidence));
      const { claims, failures } = await extractClaims(narrative, (s) => setStatus(`${cid}: ${s}`));
      const score = scoreCase(claims, k, mode);
      setResults((r) => ({ ...r, [cid]: { narrative, claims, score, failures, mode } }));
      setStatus(`${cid}: done — GP ${fmtPct(score.GP)} · ER ${fmtPct(score.ER)}${failures ? ` · ${failures} extractor chunk(s) failed to parse` : ""}`);
    } catch (e) {
      setStatus(`${cid}: request failed — ${String(e).slice(0, 160)}`);
    }
    setBusy(false);
  }

  async function runAll() {
    abortRef.current = false;
    for (let i = 0; i < CASES.length; i++) {
      if (abortRef.current) break;
      setSel(i);
      await runOne(i);
    }
    setStatus("Run complete. Rescore or export below.");
  }

  async function runAgreement() {
    const cid = kase.evidence.case_id;
    setBusy(true);
    try {
      const { claims, failures } = await extractClaims(kase.t_narrative, (s) => setStatus(`${cid} (System T): ${s}`));
      const key = (a) => JSON.stringify(a);
      const want = new Map();
      kase.t_manifest.forEach((m) => want.set(key(m), (want.get(key(m)) || 0) + 1));
      const got = new Map();
      claims.forEach((c) => { const t = key([c.type, ...c.args]); got.set(t, (got.get(t) || 0) + 1); });
      let inter = 0;
      got.forEach((n, t) => { inter += Math.min(n, want.get(t) || 0); });
      const nGot = claims.length, nWant = kase.t_manifest.length;
      const missing = [], spurious = [];
      want.forEach((n, t) => { const d = n - (got.get(t) || 0); for (let i = 0; i < d; i++) missing.push(t); });
      got.forEach((n, t) => { const d = n - (want.get(t) || 0); for (let i = 0; i < d; i++) spurious.push(t); });
      setAgree((a) => ({ ...a, [cid]: { precision: nGot ? inter / nGot : 1, recall: nWant ? inter / nWant : 1, missing, spurious, failures } }));
      setStatus(`${cid}: extractor agreement done.`);
    } catch (e) {
      setStatus(`Agreement run failed — ${String(e).slice(0, 160)}`);
    }
    setBusy(false);
  }

  function rescore() {
    setResults((r) => {
      const out = { ...r };
      Object.keys(out).forEach((cid) => {
        const k = CASES.find((c) => c.evidence.case_id === cid);
        out[cid] = { ...out[cid], score: scoreCase(out[cid].claims, k, mode), mode };
      });
      return out;
    });
  }

  function exportJSON() {
    const payload = { generated_by: "strbench-repro F-arm console",
      model: "claude-sonnet-4-6", temperature: 0, matcher_mode: mode,
      cases: results };
    const blob = new Blob([JSON.stringify(payload, null, 1)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "strbench_repro_F_arm_results.json";
    a.click();
  }

  const done = Object.values(results);
  const meanGP = done.length ? done.reduce((s, r) => s + (r.score.GP ?? 0), 0) / done.length : null;
  const meanER = done.length ? done.reduce((s, r) => s + r.score.ER, 0) / done.length : null;

  return (
    <div className="min-h-screen" style={{ background: PAPER, color: INK }}>
      {/* identity strip */}
      <div className="px-6 py-4 flex items-baseline justify-between border-b" style={{ borderColor: INK }}>
        <div>
          <div className="font-mono" style={{ fontSize: 10, letterSpacing: "0.3em", color: MUTE }}>GROUNDED NARRATIVES · STRBENCH-REPRO</div>
          <h1 className="text-xl font-semibold tracking-tight">F-arm console</h1>
        </div>
        <div className="flex gap-6 items-end">
          <Metric label="MEAN GP" value={meanGP} />
          <Metric label="MEAN ER" value={meanER} />
          <span className="font-mono pb-1" style={{ fontSize: 11, color: MUTE }}>{done.length}/{CASES.length} cases</span>
        </div>
      </div>

      {/* caution ribbon */}
      <div className="px-6 py-2 border-b" style={{ fontSize: 11, borderColor: RULE, color: MUTE }}>
        Seed-7 subset, one confirmed case per typology, exported from the current pipeline. Live calls to claude-sonnet-4-6 at temperature 0. This console was not executable in the assistant's sandbox — your first run is its smoke test; read the claim ledger before trusting aggregates.
      </div>

      <div className="flex" style={{ minHeight: "70vh" }}>
        {/* docket rail */}
        <div className="w-56 border-r shrink-0" style={{ borderColor: RULE }}>
          <div className="px-4 pt-4 pb-2 font-mono" style={{ fontSize: 10, letterSpacing: "0.25em", color: MUTE }}>CASE DOCKET</div>
          {CASES.map((c, i) => {
            const cid = c.evidence.case_id;
            const r = results[cid];
            return (
              <button key={cid} onClick={() => setSel(i)}
                className="w-full text-left px-4 py-3 border-b focus:outline-none focus-visible:ring-2"
                style={{ borderColor: RULE, background: i === sel ? "#F0F1EC" : "transparent" }}>
                <div className="font-mono text-xs">{cid}</div>
                <div className="" style={{ fontSize: 10, letterSpacing: "0.15em", color: TEAL }}>{TYP_LABEL[c.evidence.detector_typology]}</div>
                <div className="font-mono" style={{ fontSize: 10, color: r ? INK : MUTE }}>
                  {r ? `GP ${fmtPct(r.score.GP)} · ER ${fmtPct(r.score.ER)}` : `${c.evidence.transactions.length} tx in evidence`}
                </div>
              </button>
            );
          })}
          <div className="p-4 flex flex-col gap-2">
            <button onClick={runAll} disabled={busy}
              className="px-3 py-2 text-xs font-semibold text-white focus:outline-none focus-visible:ring-2 disabled:opacity-40"
              style={{ background: TEAL }}>Run all five cases</button>
            <button onClick={() => { abortRef.current = true; }} disabled={!busy}
              className="px-3 py-2 text-xs border disabled:opacity-40"
              style={{ borderColor: RULE }}>Stop after current case</button>
          </div>
        </div>

        {/* main panel */}
        <div className="flex-1 px-6 py-4">
          <div className="flex items-center gap-3 mb-4">
            <button onClick={() => setTab("run")}
              className="px-3 py-1.5 text-xs font-semibold border-b-2 focus:outline-none"
              style={{ borderColor: tab === "run" ? INK : "transparent", color: tab === "run" ? INK : MUTE }}>
              Model arm</button>
            <button onClick={() => setTab("agree")}
              className="px-3 py-1.5 text-xs font-semibold border-b-2 focus:outline-none"
              style={{ borderColor: tab === "agree" ? INK : "transparent", color: tab === "agree" ? INK : MUTE }}>
              Extractor agreement</button>
            <div className="ml-auto flex items-center gap-2">
              <span className="font-mono" style={{ fontSize: 10, letterSpacing: "0.2em", color: MUTE }}>MATCHER</span>
              {["BASE", "EXT"].map((m) => (
                <button key={m} onClick={() => setMode(m)}
                  className="px-2 py-1 font-mono border focus:outline-none"
                  style={{ fontSize: 11, borderColor: mode === m ? INK : RULE, background: mode === m ? INK : "transparent", color: mode === m ? PAPER : MUTE }}>
                  {m}</button>
              ))}
              <button onClick={rescore} className="px-2 py-1 border" style={{ fontSize: 11, borderColor: RULE }}>Rescore</button>
              <button onClick={exportJSON} disabled={!done.length}
                className="px-2 py-1 border disabled:opacity-40" style={{ fontSize: 11, borderColor: RULE }}>Export JSON</button>
            </div>
          </div>

          <div className="font-mono mb-4 px-3 py-2 border" style={{ fontSize: 11, borderColor: RULE, color: busy ? INK : MUTE }}>
            {status}
          </div>

          {tab === "run" && (
            <div className="grid grid-cols-2 gap-5">
              <div>
                <div className="flex items-center justify-between mb-1">
                  <span className="font-mono" style={{ fontSize: 10, letterSpacing: "0.25em", color: MUTE }}>NARRATIVE · {kase.evidence.case_id}</span>
                  <button onClick={() => runOne(sel)} disabled={busy}
                    className="px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-40"
                    style={{ background: TEAL }}>Run this case</button>
                </div>
                <div className="border p-3 leading-relaxed whitespace-pre-wrap" style={{ fontSize: 12, borderColor: RULE, minHeight: "10rem" }}>
                  {res ? res.narrative : "No narrative yet. Run this case to call the model on the evidence JSON."}
                </div>
                {res && (
                  <div className="mt-3 grid grid-cols-3 gap-3 border p-3" style={{ borderColor: RULE }}>
                    <Metric label="GP" value={res.score.GP} />
                    <Metric label="ER" value={res.score.ER} />
                    <Metric label="GF1" value={res.score.GF1} />
                    <div className="col-span-3 font-mono" style={{ fontSize: 11, color: MUTE }}>
                      {Object.entries(res.score.errors).length
                        ? "errors: " + Object.entries(res.score.errors).map(([k, v]) => `${k}×${v}`).join("  ")
                        : "no errors flagged"}
                      {res.failures ? `  ·  ${res.failures} extractor chunk(s) unparsed` : ""}
                      {`  ·  matcher ${res.mode}`}
                    </div>
                  </div>
                )}
              </div>
              <div>
                <div className="font-mono mb-1" style={{ fontSize: 10, letterSpacing: "0.25em", color: MUTE }}>
                  CLAIM LEDGER {res ? `· ${res.claims.length} extracted · ${res.score.nChk} checkable` : ""}
                </div>
                <div className="border overflow-y-auto" style={{ borderColor: RULE, maxHeight: "26rem" }}>
                  {res ? res.score.verdicts.map((x, i) => {
                    const ch = CHIP[x.v] || CHIP.EXCLUDED;
                    return (
                      <div key={i} className="flex items-center gap-2 px-3 py-1.5 border-b" style={{ borderColor: "#EDEEE8" }}>
                        <ClaimText c={x.c} />
                        <span className="flex-1 border-b border-dotted mx-1" style={{ borderColor: RULE }} />
                        <span className="px-1.5 py-0.5 font-mono tracking-wider shrink-0"
                          style={{ fontSize: 9, background: ch.bg, color: ch.fg }}>{ch.label}</span>
                      </div>
                    );
                  }) : <div className="p-3" style={{ fontSize: 12, color: MUTE }}>Verdicts appear here, one ruled row per claim.</div>}
                  {res && res.score.misses.length > 0 && (
                    <div className="px-3 py-2">
                      <div className="font-mono tracking-widest mb-1" style={{ fontSize: 10, color: AMBER }}>OMITTED KEY FACTS (O1)</div>
                      {res.score.misses.map((k, i) => (
                        <div key={i} className="font-mono" style={{ fontSize: 11, color: MUTE }}>{k.map(String).join(" · ")}</div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {tab === "agree" && (
            <div className="max-w-3xl">
              <p className="mb-3" style={{ fontSize: 12, color: MUTE }}>
                Runs the frozen LLM extractor on the embedded System T narrative for this case and compares the
                extracted claim multiset against the by-construction manifest. This is the automatable half of the
                extractor audit; sample 20% for human review per the protocol.
              </p>
              <button onClick={runAgreement} disabled={busy}
                className="px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-40 mb-4"
                style={{ background: TEAL }}>Run agreement on {kase.evidence.case_id}</button>
              {ag && (
                <div className="border p-3" style={{ borderColor: RULE }}>
                  <div className="flex gap-8 mb-2">
                    <Metric label="PRECISION" value={ag.precision} />
                    <Metric label="RECALL" value={ag.recall} />
                    <span className="font-mono self-end" style={{ fontSize: 11, color: MUTE }}>
                      {ag.failures ? `${ag.failures} chunk(s) unparsed` : "all chunks parsed"}</span>
                  </div>
                  {ag.missing.length > 0 && (<div className="mb-2">
                    <div className="font-mono tracking-widest" style={{ fontSize: 10, color: AMBER }}>MISSED BY EXTRACTOR</div>
                    {ag.missing.slice(0, 20).map((t, i) => <div key={i} className="font-mono" style={{ fontSize: 11, color: MUTE }}>{t}</div>)}
                  </div>)}
                  {ag.spurious.length > 0 && (<div>
                    <div className="font-mono tracking-widest" style={{ fontSize: 10, color: ALARM }}>SPURIOUS / MISFORMATTED</div>
                    {ag.spurious.slice(0, 20).map((t, i) => <div key={i} className="font-mono" style={{ fontSize: 11, color: MUTE }}>{t}</div>)}
                  </div>)}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="px-6 py-3 border-t font-mono" style={{ fontSize: 10, borderColor: RULE, color: MUTE }}>
        Matcher: BASE = paper spec (day-granularity, channel and ordering excluded) · EXT = timestamp granularity + CHANNEL + ORDER claims. Aggregates recomputed from the narrative's own cited transaction set. Export carries narratives, claims, verdicts, and matcher mode for the audit trail.
      </div>
    </div>
  );
}
