const axios = require("axios");

async function getToken() {
  const response = await axios.post(
    "http://20.207.122.201/evaluation-service/auth",
    {
      email: "av.sc.u4aie23123@av.students.amrita.edu",
      name: "mamidala sathvika",
      rollNo: "av.sc.u4aie23123",
      accessCode: "PTBMmQ",
      clientID: "85ac983a-5485-4f92-afff-d35b3512a2fc",
      clientSecret: "cdBxzARjMAFhQUMY"
    },
    { timeout: 15000 }
  );
  return response.data.access_token;
}

async function Log(stack, level, pkg, message) {
  try {
    const token = await getToken();
    const response = await axios.post(
      "http://20.207.122.201/evaluation-service/logs",
      { stack: stack, level: level, package: pkg, message: message },
      {
        headers: {
          Authorization: "Bearer " + token,
          "Content-Type": "application/json"
        },
        timeout: 15000
      }
    );
    console.log("SUCCESS");
    console.log(response.data);
  } catch (error) {
    console.log("LOGGING FAILED");
    if (error.response) {
      console.log(error.response.status);
      console.log(error.response.data);
    } else {
      console.log(error.message);
    }
  }
}

module.exports = { Log };