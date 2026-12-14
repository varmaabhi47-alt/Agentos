interface AnalysisEnv { DB: D1Database }
interface PostRow { id:string; subreddit:string; title:string; permalink:string; score:number|null; num_comments:number|null; created_utc:number|null }
const TOPICS:Record<string,string[]> = {
  AI:["ai","artificial intelligence","llm","gpt","claude","gemini","machine learning","neural network"],
  Technology:["technology","software","hardware","app","open source","developer","programming"],
  Business:["business","startup","funding","revenue","market","company","investor"],
  Science:["science","research","study","experiment","space","physics","biology"],
  Gaming:["game","gaming","steam","playstation","xbox","nintendo"],
  Crypto:["bitcoin","crypto","ethereum","blockchain","token","defi"],
  Politics:["election","government","policy","president","parliament","political"]
};
const POSITIVE=["great","love","excellent","best","success","improved","helpful","excited","win"];
const NEGATIVE=["bad","hate","worst","fail","broken","scam","problem","angry","crash"];
function matches(text:string,words:string[]){const t=" "+text.toLowerCase().replace(/[^a-z0-9]+/g," ")+" ";return words.filter(w=>t.includes(" "+w.toLowerCase().replace(/[^a-z0-9]+/g," ")+" "))}
export async function analyzePosts(env:AnalysisEnv){
  const q=await env.DB.prepare("SELECT id,subreddit,title,permalink,score,num_comments,created_utc FROM collected_posts ORDER BY created_utc DESC LIMIT 500").all<PostRow>();
  const posts=q.results||[];
  if(!posts.length)return {ok:true,analyzed:0,insights:0,reason:"No collected posts yet."};
  const generated:Array<{type:string;title:string;summary:string;evidence:unknown}>=[];
  const topicCounts=Object.entries(TOPICS).map(([topic,terms])=>({topic,count:posts.filter(p=>matches(p.title,terms).length>0).length,examples:posts.filter(p=>matches(p.title,terms).length>0).slice(0,3).map(p=>({subreddit:p.subreddit,title:p.title,permalink:p.permalink}))})).filter(x=>x.count>0).sort((a,b)=>b.count-a.count);
  for(const t of topicCounts.slice(0,5))generated.push({type:"topic",title:t.topic+" discussion detected",summary:t.count+" of the latest "+posts.length+" collected post titles matched the transparent "+t.topic+" keyword rules.",evidence:t.examples});
  const ranked=[...posts].sort((a,b)=>((b.score||0)+2*(b.num_comments||0))-((a.score||0)+2*(a.num_comments||0))).slice(0,5);
  if(ranked.length)generated.push({type:"engagement",title:"Most-engaged collected discussions",summary:"Ranked by a simple engagement proxy: Reddit score + 2 × comment count. This is not a quality or sentiment score.",evidence:ranked.map(p=>({subreddit:p.subreddit,title:p.title,score:p.score||0,comments:p.num_comments||0,permalink:p.permalink}))});
  const positive=posts.reduce((n,p)=>n+matches(p.title,POSITIVE).length,0),negative=posts.reduce((n,p)=>n+matches(p.title,NEGATIVE).length,0);
  generated.push({type:"language",title:"Title-language pulse (experimental)",summary:"Keyword counts only: "+positive+" positive-word matches and "+negative+" negative-word matches across titles. This is not a validated sentiment model.",evidence:{positiveTerms:POSITIVE,negativeTerms:NEGATIVE}});
  await env.DB.batch(generated.map(x=>env.DB.prepare("INSERT INTO agent_insights(insight_type,title,summary,evidence_json) VALUES(?,?,?,?)").bind(x.type,x.title,x.summary,JSON.stringify(x.evidence))));
  await env.DB.prepare("DELETE FROM agent_insights WHERE id NOT IN (SELECT id FROM agent_insights ORDER BY id DESC LIMIT 100)").run();
  return {ok:true,analyzed:posts.length,insights:generated.length};
}
