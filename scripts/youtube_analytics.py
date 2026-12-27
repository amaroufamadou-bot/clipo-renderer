#!/usr/bin/env python3
"""Fetch private Wealth Factory channel analytics using OAuth refresh-token credentials."""
import json, os
from datetime import date, timedelta
from pathlib import Path
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
SCOPES = [
 "https://www.googleapis.com/auth/youtube",
 "https://www.googleapis.com/auth/youtube.readonly",
 "https://www.googleapis.com/auth/youtube.upload",
 "https://www.googleapis.com/auth/yt-analytics.readonly",
 "https://www.googleapis.com/auth/yt-analytics-monetary.readonly",
]
def main():
 end_date=os.getenv("END_DATE") or (date.today()-timedelta(days=2)).isoformat()
 start_date=os.getenv("START_DATE") or (date.today()-timedelta(days=29)).isoformat()
 creds=Credentials(token=None,refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],token_uri="https://oauth2.googleapis.com/token",client_id=os.environ["YOUTUBE_CLIENT_ID"],client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],scopes=SCOPES)
 yt=build("youtube","v3",credentials=creds,cache_discovery=False)
 ya=build("youtubeAnalytics","v2",credentials=creds,cache_discovery=False)
 channels=yt.channels().list(part="snippet,statistics",mine=True).execute().get("items",[])
 if not channels: raise RuntimeError("No accessible YouTube channel for this Google account.")
 ch=channels[0]
 if ch["id"] != os.getenv("EXPECTED_CHANNEL_ID","UCxIYCYHHdeGSRkvYWPvHlbg"):
  raise RuntimeError("Authenticated channel ID does not match Wealth Factory. Refusing to continue.")
 result={"channel_id":ch["id"],"channel_title":ch["snippet"]["title"],"subscriber_count":ch.get("statistics",{}).get("subscriberCount"),"video_count":ch.get("statistics",{}).get("videoCount"),"view_count":ch.get("statistics",{}).get("viewCount"),"period":{"start":start_date,"end":end_date}}
 result["daily_analytics"]=ya.reports().query(ids="channel==MINE",startDate=start_date,endDate=end_date,metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost,likes,comments,shares",dimensions="day",sort="day").execute()
 try:
  result["estimated_revenue"]=ya.reports().query(ids="channel==MINE",startDate=start_date,endDate=end_date,metrics="estimatedRevenue,estimatedAdRevenue,estimatedRedPartnerRevenue,playbackBasedCpm").execute()
 except Exception as exc:
  result["estimated_revenue_note"]=str(exc)
 Path("wealth-factory-analytics.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
