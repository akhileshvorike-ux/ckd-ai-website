import { initializeApp } from "https://www.gstatic.com/firebasejs/13.4.0/firebase-app.js";

import {
    getAuth,
    sendPasswordResetEmail,
    signInWithEmailAndPassword,
    createUserWithEmailAndPassword,
    signOut
} from "https://www.gstatic.com/firebasejs/13.4.0/firebase-auth.js";

const firebaseConfig = {
    apiKey: "AIzaSyAK0VMGrQrfxV1AwO8nvvFqyhkKnCdYaOE",
    authDomain: "ckd-ai-c4908.firebaseapp.com",
    projectId: "ckd-ai-c4908",
    storageBucket: "ckd-ai-c4908.firebasestorage.app",
    messagingSenderId: "100123154156",
    appId: "1:100123154156:web:1b66c1f9ca7a860da3b7c9"
};

const app = initializeApp(firebaseConfig);

const auth = getAuth(app);

export {
    auth,
    sendPasswordResetEmail,
    signInWithEmailAndPassword,
    createUserWithEmailAndPassword,
    signOut
};

console.log("Firebase initialized successfully");