import React from 'react';
import { useFooter } from './FooterContext';
import './Footer.css';

const Footer = () => {
  const { activeFooterSection } = useFooter();

  const sectionContent = {
    services: {
      title: "Our Services",
      content: (
        <>
          <p>Discover our premium beauty solutions:</p>
          <ul>
            <li>AI Skin Analysis</li>
            <li>Personalized Product Matching</li>
            <li>Virtual Makeup Try-On</li>
            <li>Skincare Routine Builder</li>
          </ul>
        </>
      )
    },
    about: {
      title: "About Us",
      content: (
        <>
          <p className="mission-statement">
            Founded in 2023, we revolutionize beauty through technology.
          </p>
          <p>10,000+ satisfied customers worldwide</p>
        </>
      )
    },
    contact: {
      title: "Contact Us",
      content: (
        <div className="contact-details">
          <p>Email: contact@beautyai.com</p>
          <p>Phone: (123) 456-7890</p>
          <p>Address: 123 Beauty Lane</p>
        </div>
      )
    },
    privacy: {
      title: "Privacy Policy",
      content: (
        <>
          <p>Your data security is our priority.</p>
          <div className="legal-links">
            <a href="/privacy">Full Policy</a>
            <span>•</span>
            <a href="/cookies">Cookie Settings</a>
          </div>
        </>
      )
    }
  };

  return (
    <footer className="main-footer">
      <div className="footer-container">
        {activeFooterSection ? (
          <div className="footer-section highlighted">
            <h3>{sectionContent[activeFooterSection].title}</h3>
            {sectionContent[activeFooterSection].content}
          </div>
        ) : (
          <div className="footer-default">
            <p>© {new Date().getFullYear()} BeautyAI</p>
            <div className="legal-links">
            </div>
          </div>
        )}
      </div>
    </footer>
  );
};

export default Footer;