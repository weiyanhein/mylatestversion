// src/api.js
import axios from 'axios';

const API = axios.create({
    baseURL: 'http://localhost:8000/api', // Your backend URL
});

export const fetchData = () => API.get('/data');
export const createData = (newData) => API.post('/data', newData);