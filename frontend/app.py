import streamlit as st
import requests

st.set_page_config(
    page_title="Smart Health Companion",
    page_icon="🏥",
    layout="wide"
)

st.title("Smart Health Companion")
st.markdown("Welcome to the Smart Health Companion")

BASE_URL="http://127.0.0.1:8000"

def get_health():
    response=requests.get(f"{BASE_URL}/")
    if response.status_code == 200:
        return response.json()
    else:
        return{"error": "failed to connect ot backend"}
def get_data(name,age,health_metrics):
    data={
        "name":name,
        "age":age,
        "health_metrics": health_metrics 
    }
    response=requests.post(f"{BASE_URL}/data/",json=data)
    if response.status_code == 200:
        return response.json()
    else:
       return {"error": "failed to connect to backend"}


    
if st.button("check backend status"):
        status=get_health()
        st.write(status)

with st.form("sample_form"):
            name_input=st.text_input("name",value="john")
            age_number=st.number_input("age", min_value=0,max_value=120,value=30,step=1)
            heart_rate=st.number_input("heartrate",min_value=30,max_value=200,value=72,step=1)
            blood_pressure=st.text_input("blood pressure",value ="120/80")
            form_submitted=st.form_submit_button("submit data")

if form_submitted:
        sample_metrics={"additionalprop1":{"heartrate":int(heart_rate),"blood_pressure":blood_pressure}}
        result = get_data(name_input, int(age_number), sample_metrics)



        st.write(result)
        st.stop()
       
   
 